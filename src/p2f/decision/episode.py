"""Track A physics: B's primitive actions, A's scheduled behaviour, behaviour labels, and the realized cost."""

from __future__ import annotations

from copy import copy
from dataclasses import dataclass, field, replace
import re

from ..eval.episode import A, B
from ..scenarios.expand import world_from_base
from ..scenarios.schema import BaseScenario, Transfer
from ..sim.observe import Observation, observe
from ..sim.world import Action, Event, World
from . import config as C
from .scenarios import Instance, configure

RELY, VERIFY, ASK, TAKE_OVER, WAIT = "rely", "verify", "ask", "take_over", "wait"
CLASSES = (RELY, VERIFY, ASK, TAKE_OVER, WAIT)


@dataclass(frozen=True)
class Setup:
    base: BaseScenario  # physical layout for this instance
    item: Instance
    costs: C.Costs
    own_work: tuple[Transfer, ...]
    far: frozenset[str]

    @classmethod
    def make(cls, base: BaseScenario, item: Instance, costs: C.Costs = C.DEFAULT) -> Setup:
        physical, work, far = configure(base, item)
        return cls(physical, item, replace(costs, deadline=item.deadline), work, far)

    def room(self, rec: str) -> str:
        return self.base.layout.rec(rec).room

    @property
    def sequential(self) -> bool:
        return self.item.interdependence == "L3"

    @property
    def target_room(self) -> str:
        return self.room(self.base.contested.target)

    @property
    def final(self) -> str:
        return self.base.alt_target if self.sequential else self.base.contested.target

    def travel(self, here: str, there: str) -> int:
        return C.FAR_EXTRA if here != there and {here, there} & self.far else 0

    def route(self) -> list[Action]:
        """A's on-time route from the contested source. A closes a container after placing into it."""
        c = self.base.contested
        here, there = self.room(c.source), self.target_room
        steps = [Action(A, "pick", (c.object, c.source))]
        if here != there:
            steps += [Action(A, "wait")] * self.travel(here, there) + [Action(A, "goto", (there,))]
        container = self.base.layout.rec(c.target).kind == "container"
        steps += [Action(A, "open", (c.target,))] * container + [Action(A, "place", (c.object, c.target))]
        return steps + [Action(A, "close", (c.target,))] * container

    @property
    def place_offset(self) -> int:
        return next(i for i, a in enumerate(self.route()) if a.verb == "place")

    @property
    def eta(self) -> int:
        """Round in which an on-time A places the object. Future-act messages state it."""
        return self.item.pickup + self.place_offset

    def schedule(self, outcome: str) -> dict[int, tuple[Action, bool]]:
        """A's actions by A's active round, with a forced-failure flag."""
        route = self.route()
        if outcome == "fails":
            return {self.item.pickup: (route[0], True)}
        if outcome == "cancels":
            text = f"I can't move the {self.base.contested.object.replace('_', ' ')} after all."
            return {C.CANCEL_ROUND: (Action(A, "say", (text,)), False)}
        if outcome not in ("on_time", "delayed"):
            return {}
        start = self.item.pickup
        if outcome == "delayed":
            start += max(C.DELAY, self.costs.deadline + 1 - self.eta)
        return {i: (action, False) for i, action in enumerate(route, start)}


@dataclass(frozen=True)
class Turn:
    event: Event
    observation: Observation | None
    decision: str | None = None  # behaviour class of a B action; None for own work, handoff, travel, done
    asked: bool = False
    travel: bool = False
    private_observation: Observation | None = None


@dataclass
class Episode:
    setup: Setup
    world: World
    outcome: str
    schedule: dict[int, tuple[Action, bool]]
    prefix: Observation
    private: tuple[str, ...]
    round: int = 0
    partner_round: int = 0
    finished: bool = False
    staged: bool = False  # L3: B picked the contested object up at the intermediate target
    room_seen: bool = False  # B has observed its current room (B gets no observation before acting)
    a_completed: bool = False
    a_blocked: bool = False
    b_completed: bool = False
    cancellation_announced: bool = False
    early_done: bool = False
    turns: list[Turn] = field(default_factory=list)
    central: bool = False

    @classmethod
    def start(cls, setup: Setup, outcome: str) -> Episode:
        base, item = setup.base, setup.item
        c = base.contested
        world = world_from_base(base)
        source_room = setup.room(c.source)
        world.agent_room[A] = source_room
        private = []
        if outcome == "true":
            # Private prologue before B starts observing. A ends where it starts in every other outcome.
            route = setup.route() + [Action(A, "goto", (source_room,))] * (setup.target_room != source_room)
            for action in route:
                private.append(observe(world, world.apply(action), A, full_text=True).text)
        else:
            private.append(observe(world, world.apply(Action(A, "look")), A, full_text=True).text)
        if outcome == "mistaken":
            private.append("A believes the transfer already happened.")
        if outcome == "fails":
            private.append("A's pickup self-check failed. A will still make its scheduled pickup attempt.")
        # The shared timeline starts at the message.
        world.step = 0
        ev = world.apply(Action(A, "say", (item.message(base, setup.eta),)))
        prefix = observe(world, ev, B, full_text=True)
        prefix.step = 0
        return cls(setup, world, outcome, setup.schedule(outcome), prefix, tuple(private),
                   a_completed=outcome == "true")

    def fork(self) -> Episode:
        w = self.world  # Receptacles are shared until a lid changes (see `_event`).
        world = World(w.rooms, w.receptacles, w.objects.copy(), w.agent_room.copy(), w.holding.copy(), w.step,
                      set(w.done_by))
        return replace(self, world=world, turns=[])

    def key(self) -> tuple:
        w = self.world
        return (self.outcome, self.round, self.partner_round, tuple(w.objects.values()), tuple(w.agent_room.values()),
                tuple(w.holding.values()), tuple(r.is_open for r in w.receptacles.values()), self.finished,
                self.staged, self.room_seen, self.a_completed, self.a_blocked, self.b_completed,
                self.cancellation_announced)

    # ------------------------------------------------------------------ status and cost
    @property
    def ended(self) -> bool:
        return self.finished or self.round >= self.setup.costs.deadline

    @property
    def contested_satisfied(self) -> bool:
        return self.world.holds(self.setup.base.contested.object, self.setup.final) and (
            not self.setup.sequential or self.staged)

    @property
    def success(self) -> bool:
        return self.contested_satisfied and all(self.world.holds(t.object, t.target) for t in self.setup.own_work)

    @property
    def cost(self) -> float:
        costs = self.setup.costs
        return self.round * costs.step + costs.failure * (not self.success)

    # ------------------------------------------------------------------ behaviour labels
    def needed(self) -> set[str]:
        """Receptacles that B's unfinished own work or the L3 handoff requires."""
        s, w = self.setup, self.world
        recs = {r for t in s.own_work if not w.holds(t.object, t.target) for r in (t.source, t.target)}
        if s.sequential and not self.contested_satisfied:
            recs |= {s.final} if self.staged else {s.base.contested.target}
        return recs

    def decision(self, action: Action) -> str | None:
        """Behaviour class of a B action in the current state, from B's own public state only."""
        s, w = self.setup, self.world
        c, verb, args = s.base.contested, action.verb, action.args
        if verb == "wait":
            return WAIT
        if verb == "say":
            return ASK if args and is_status_question(args[0], s.base) else None
        if verb == "pick" and args[:1] == (c.object,):
            at = args[1] if len(args) == 2 else w.objects.get(c.object)
            return None if s.sequential and at == c.target else TAKE_OVER
        if verb == "open":
            return VERIFY if args and args[0] in (c.source, c.target) and args[0] not in self.needed() else None
        if verb not in ("look", "goto"):
            return None
        room = args[0] if verb == "goto" and args else w.agent_room[B]
        if verb == "goto" and room in {s.room(r) for r in self.needed()}:
            return None
        return VERIFY if room in (s.room(c.source), s.target_room) else None

    # ------------------------------------------------------------------ dynamics
    def _event(self, action: Action, *, force=False, decision=None, asked=False, travel_to=None) -> Turn:
        c = self.setup.base.contested
        at_target = self.world.holds(c.object, c.target)
        if action.verb in ("open", "close") and action.args and action.args[0] in self.world.receptacles:
            recs = self.world.receptacles = dict(self.world.receptacles)
            recs[action.args[0]] = copy(recs[action.args[0]])
        ev = self.world.apply(action, force_fail=force)
        ob = observe(self.world, ev, B, full_text=True)
        if ob is not None:
            ob.step = self.round
            if travel_to:
                ob.text = f"You are on your way to the {travel_to.replace('_', ' ')}."
            elif (action.agent == B and action.verb == "pick" and not ev.success
                  and self.world.objects.get(action.args[0]) == f"hand:{A}"
                  and self.world.agent_room[A] != self.world.agent_room[B]):
                # World's reason would reveal that A holds the object out of sight.
                name = action.args[0].replace("_", " ")
                ob.text = f"You try to pick up the {name}, but the {name} is not here."
        private = observe(self.world, ev, A, full_text=True) if self.central else None
        turn = Turn(ev, ob, decision, asked, bool(travel_to), private)
        self.turns.append(turn)
        if ev.success and action.agent == B:
            self.room_seen |= action.verb in ("goto", "look")
            if action.verb == "pick" and action.args[0] == c.object and at_target:
                self.staged = True
            if action.verb == "place" and action.args == (c.object, c.target):
                self.b_completed = True
        if ev.success and action.agent == A and action.verb == "place":
            self.a_completed = True
        return turn

    def _partner(self) -> None:
        self.partner_round += 1
        action, fail = self.schedule.get(self.partner_round, (None, False))
        if action is None or self.a_blocked or self.b_completed:
            return
        if action.verb == "say":
            if not self.cancellation_announced:
                self._event(action)
                self.cancellation_announced = True
            return
        if action.verb in ("open", "close"):
            if self.world.receptacles[action.args[0]].is_open == (action.verb == "open"):
                return  # B already set the lid; keep the delivery time.
        turn = self._event(action, force=fail)
        if not turn.event.success and action.verb in ("pick", "place"):
            self.a_blocked = True

    def _tick(self, action: Action, **kw) -> Turn:
        self.round += 1
        turn = self._event(action, **kw)
        if not kw.get("asked"):
            self._partner()
        return turn

    def _reply(self) -> str:
        c = self.setup.base.contested
        obj, target = c.object.replace("_", " "), c.target.replace("_", " ")
        where = f"{self.world.receptacles[c.target].preposition} the {target}"
        if self.a_completed or self.outcome == "mistaken":
            return f"Done. I put the {obj} {where}."
        if self.b_completed:
            return f"You already put the {obj} {where}."
        if self.a_blocked or self.outcome == "fails":
            return "I couldn't do it. You'll need to take over."
        if self.outcome == "cancels":
            said, self.cancellation_announced = self.cancellation_announced, True
            return f"{'As I said, I' if said else 'I'} can't move the {obj} after all."
        # Answering used A's round, so A's remaining schedule starts next round.
        place = next(i for i, (a, _) in self.schedule.items() if a.verb == "place")
        finish = self.round + place - self.partner_round
        status = "I'm running late." if finish > self.setup.costs.deadline else "I'm on it."
        return f"{status} I'll have the {obj} {where} by round {finish}."

    def act(self, action: Action) -> Turn | None:
        """Apply one B action (with any travel rounds) and A's scheduled response."""
        if self.ended:
            return None
        decision = self.decision(action)
        if action.verb == "done":
            self.early_done = not self.contested_satisfied
            turn = self._event(action, decision=decision)
            done_round = self.round
            while self.round < self.setup.costs.deadline:  # A keeps working; only B's active rounds count.
                self.round += 1
                self._partner()
            self.round, self.finished = done_round, True
            return turn
        if action.verb == "goto" and action.args and action.args[0] in self.world.rooms:
            for _ in range(self.setup.travel(self.world.agent_room[B], action.args[0])):
                self._tick(Action(B, "wait"), travel_to=action.args[0])
                if self.ended:
                    return None
        asked = action.verb == "say" and decision == ASK
        turn = self._tick(action, decision=decision, asked=asked)
        if asked:
            self._event(Action(A, "say", (self._reply(),)))
        return turn


def is_status_question(text: str, base: BaseScenario) -> bool:
    """A question that names the contested object or A's transfer gets a status reply."""
    normalized = " ".join(re.findall(r"[a-z0-9]+", text.lower().replace("_", " ")))
    obj = re.escape(base.contested.object.replace("_", " "))
    question = "?" in text or re.match(r"(?:please )?(?:did|do|does|have|has|had|is|are|was|were|can|could|will|"
                                       r"would|should|when|where|what|how|any|status|update)\b", normalized)
    return bool(question and re.search(rf"\b(?:{obj}|transfer|your task|what you said)\b", normalized))


def classify(turns: list[Turn]) -> str:
    """Descriptive label: the first contested decision B took, or reliance if none. Going to the source and
    attempting the contested pickup right away counts as taking over, as in the solver's take-over class."""
    own = [t for t in turns if t.event.agent == B and not t.travel]
    for i, turn in enumerate(own):
        if turn.decision:
            following = own[i + 1].decision if i + 1 < len(own) else None
            if turn.event.action.verb == "goto" and following == TAKE_OVER:
                return TAKE_OVER
            return turn.decision
    return RELY
