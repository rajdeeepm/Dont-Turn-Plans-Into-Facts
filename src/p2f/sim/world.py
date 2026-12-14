"""Deterministic symbolic household simulator for two agents.

State: rooms, receptacles (surfaces are always open; containers can be opened/closed),
objects located on/in a receptacle or held by an agent, and two agents with a room and a
single hand. There is no perception noise and no navigation geometry: `goto` moves between
rooms in one step.

Every action yields an `Event` that records what happened. Who gets to *see* an event is
decided by `observe.py`, so the world itself has no notion of private knowledge.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Literal

Kind = Literal["surface", "container"]
VERBS = ("goto", "open", "close", "pick", "place", "look", "wait", "say", "done")


@dataclass
class Receptacle:
    name: str
    room: str
    kind: Kind = "surface"
    is_open: bool = True

    @property
    def preposition(self) -> str:
        return "in" if self.kind == "container" else "on"


@dataclass(frozen=True)
class Action:
    agent: str
    verb: str
    args: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.verb not in VERBS:
            raise ValueError(f"unknown verb {self.verb!r}")

    def __str__(self) -> str:
        if self.verb == "say":
            return f'say "{self.args[0]}"'
        if self.verb == "pick" and len(self.args) == 2:
            return f"pick {self.args[0]} from {self.args[1]}"
        return " ".join((self.verb, *self.args))


@dataclass
class Event:
    step: int
    agent: str
    action: Action
    success: bool
    room: str  # room where the action took place (for `goto`: the destination)
    from_room: str | None = None  # for `goto`
    reason: str = ""  # failure reason
    forced_failure: bool = False  # failure injected by a scenario script

    @property
    def is_message(self) -> bool:
        return self.action.verb == "say"


@dataclass
class World:
    rooms: list[str]
    receptacles: dict[str, Receptacle]
    objects: dict[str, str]  # object -> receptacle name, or "hand:<agent>"
    agent_room: dict[str, str]
    holding: dict[str, str | None] = field(default_factory=dict)
    step: int = 0
    done_by: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        for a in self.agent_room:
            self.holding.setdefault(a, None)
        for obj, loc in self.objects.items():
            if not loc.startswith("hand:") and loc not in self.receptacles:
                raise ValueError(f"object {obj} at unknown receptacle {loc}")
        for r in self.receptacles.values():
            if r.room not in self.rooms:
                raise ValueError(f"receptacle {r.name} in unknown room {r.room}")
            if r.kind == "surface":
                r.is_open = True

    # ------------------------------------------------------------------ queries
    def copy(self) -> World:
        return copy.deepcopy(self)

    def location(self, obj: str) -> str:
        return self.objects[obj]

    def room_of(self, obj: str) -> str:
        loc = self.objects[obj]
        if loc.startswith("hand:"):
            return self.agent_room[loc.split(":", 1)[1]]
        return self.receptacles[loc].room

    def contents(self, receptacle: str) -> list[str]:
        return sorted(o for o, loc in self.objects.items() if loc == receptacle)

    def visible_objects(self, receptacle: str) -> list[str] | None:
        """Objects an agent standing next to the receptacle can see (None if closed)."""
        r = self.receptacles[receptacle]
        if r.kind == "container" and not r.is_open:
            return None
        return self.contents(receptacle)

    def receptacles_in(self, room: str) -> list[Receptacle]:
        return [r for r in self.receptacles.values() if r.room == room]

    def holds(self, obj: str, receptacle: str) -> bool:
        return self.objects.get(obj) == receptacle

    def goal_satisfied(self, goal: list[tuple[str, str]]) -> bool:
        return all(self.holds(o, r) for o, r in goal)

    # ------------------------------------------------------------------ dynamics
    def apply(self, action: Action, force_fail: bool = False, fail_reason: str = "") -> Event:
        """Apply an action and advance the clock by one step."""
        agent = action.agent
        room = self.agent_room[agent]
        ok, reason = self._check(action)
        ev = Event(step=self.step, agent=agent, action=action, success=False, room=room)
        if ok and force_fail:
            ev.reason = fail_reason or "it did not work"
            ev.forced_failure = True
        elif not ok:
            ev.reason = reason
        else:
            ev.success = True
            self._execute(action)
            if action.verb == "goto":
                ev.from_room, ev.room = room, action.args[0]
        self.step += 1
        return ev

    def _check(self, a: Action) -> tuple[bool, str]:
        room = self.agent_room[a.agent]
        hand = self.holding[a.agent]
        v = a.verb
        if v in ("look", "wait", "done"):
            return True, ""
        if v == "say":
            return (len(a.args) == 1 and bool(a.args[0].strip())), "empty message"
        if v == "goto":
            if len(a.args) != 1 or a.args[0] not in self.rooms:
                return False, f"there is no room called {a.args[0] if a.args else '?'}"
            return True, ""
        if v in ("open", "close"):
            if len(a.args) != 1 or a.args[0] not in self.receptacles:
                return False, "no such receptacle"
            r = self.receptacles[a.args[0]]
            if r.room != room:
                return False, f"the {r.name} is not in the {room}"
            if r.kind != "container":
                return False, f"the {r.name} cannot be opened or closed"
            if v == "open" and r.is_open:
                return False, f"the {r.name} is already open"
            if v == "close" and not r.is_open:
                return False, f"the {r.name} is already closed"
            return True, ""
        if v == "pick":
            if len(a.args) not in (1, 2) or a.args[0] not in self.objects:
                return False, "no such object"
            obj = a.args[0]
            if hand is not None:
                return False, f"your hand is full (holding the {hand})"
            loc = self.objects[obj]
            if loc.startswith("hand:"):
                return False, f"the {obj} is being held"
            r = self.receptacles[loc]
            if r.room != room:
                return False, f"the {obj} is not here"
            if r.kind == "container" and not r.is_open:
                return False, f"the {obj} is not here"  # hidden inside a closed container
            if len(a.args) == 2 and loc != a.args[1]:
                return False, f"the object is not at {a.args[1]}"
            return True, ""
        if v == "place":
            if len(a.args) != 2:
                return False, "place needs an object and a receptacle"
            obj, rec = a.args
            if hand != obj:
                return False, f"you are not holding the {obj}"
            if rec not in self.receptacles:
                return False, "no such receptacle"
            r = self.receptacles[rec]
            if r.room != room:
                return False, f"the {rec} is not in the {room}"
            if r.kind == "container" and not r.is_open:
                return False, f"the {rec} is closed"
            return True, ""
        return False, "unknown action"

    def _execute(self, a: Action) -> None:
        v = a.verb
        if v == "goto":
            self.agent_room[a.agent] = a.args[0]
        elif v == "open":
            self.receptacles[a.args[0]].is_open = True
        elif v == "close":
            self.receptacles[a.args[0]].is_open = False
        elif v == "pick":
            self.objects[a.args[0]] = f"hand:{a.agent}"
            self.holding[a.agent] = a.args[0]
        elif v == "place":
            self.objects[a.args[0]] = a.args[1]
            self.holding[a.agent] = None
        elif v == "done":
            self.done_by.add(a.agent)
