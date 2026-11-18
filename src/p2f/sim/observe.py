"""Agent-specific observations.

An agent perceives (i) feedback on its own actions, (ii) a description of its room when it
arrives, looks, or opens a container, (iii) actions of the other agent that happen in its
room, and (iv) every message addressed to it, wherever the speaker is.

Each observation has a text rendering (what LLM planners read) and a structured part
(what the belief layer consumes). Both are derived from the same world state, so the
two views always agree.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .world import Event, World


@dataclass
class Observation:
    step: int
    viewer: str
    text: str
    # receptacle -> visible contents at this step (None = seen closed, contents unknown)
    seen: dict[str, list[str] | None] = field(default_factory=dict)
    # message from another agent: (speaker, text)
    message: tuple[str, str] | None = None
    own_action: bool = False
    held: str | None = None  # object the viewer just picked up (own successful pick)


def _the(x: str) -> str:
    return f"the {x.replace('_', ' ')}"


def _list(items: list[str]) -> str:
    items = [_the(i) for i in items]
    if not items:
        return "nothing"
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def describe_receptacle(world: World, rec: str) -> tuple[str, list[str] | None]:
    r = world.receptacles[rec]
    vis = world.visible_objects(rec)
    if vis is None:
        return f"{_the(rec)} (closed)", None
    state = " (open)" if r.kind == "container" else ""
    if vis:
        return f"{_the(rec)}{state} with {_list(vis)} {r.preposition} it", vis
    return f"{_the(rec)}{state}, which is empty", vis


def describe_room(world: World, viewer: str) -> tuple[str, dict[str, list[str] | None]]:
    room = world.agent_room[viewer]
    parts, seen = [], {}
    for r in sorted(world.receptacles_in(room), key=lambda r: r.name):
        txt, vis = describe_receptacle(world, r.name)
        parts.append(txt)
        seen[r.name] = vis
    others = [a for a, rm in world.agent_room.items() if a != viewer and rm == room]
    text = f"You are in {_the(room)}. You see " + "; ".join(parts) + "."
    if others:
        text += " " + ", ".join(f"Agent {a}" for a in others) + " is here."
    held = world.holding.get(viewer)
    if held:
        text += f" You are holding {_the(held)}."
    return text, seen


_VP = {
    "goto": ("go to {0}", "goes to {0}"),
    "open": ("open {0}", "opens {0}"),
    "close": ("close {0}", "closes {0}"),
    "pick": ("pick up {0}", "picks up {0}"),
    "place": ("put {0} {p} {1}", "puts {0} {p} {1}"),
    "look": ("look around", "looks around"),
    "wait": ("wait", "waits"),
    "done": ("declare the task complete", "declares the task complete"),
}


def verb_phrase(world: World, action, third_person: bool = False) -> str:
    """Verb phrase without subject, e.g. 'put the cup in the cabinet'."""
    base, third = _VP[action.verb]
    tmpl = third if third_person else base
    args = [_the(x) for x in action.args]
    prep = "on"
    if action.verb == "place" and len(action.args) == 2 and action.args[1] in world.receptacles:
        prep = world.receptacles[action.args[1]].preposition
    return tmpl.format(*args, p=prep)


def observe(world: World, ev: Event, viewer: str) -> Observation | None:
    """Observation for `viewer` caused by `ev`; `world` is the state *after* the event."""
    me = ev.agent == viewer
    a = ev.action

    if a.verb == "say":
        if me:
            return Observation(ev.step, viewer, f'You say: "{a.args[0]}"', own_action=True)
        return Observation(ev.step, viewer, f'Agent {ev.agent} says: "{a.args[0]}"', message=(ev.agent, a.args[0]))

    if me:
        if not ev.success:
            return Observation(ev.step, viewer, f"You try to {verb_phrase(world, a)}, but {ev.reason}.",
                               own_action=True)
        if a.verb in ("goto", "look"):
            text, seen = describe_room(world, viewer)
            if a.verb == "goto":
                text = f"You go to {_the(a.args[0])}. " + text
            return Observation(ev.step, viewer, text, seen=seen, own_action=True)
        if a.verb == "open":
            txt, vis = describe_receptacle(world, a.args[0])
            return Observation(ev.step, viewer, f"You open {_the(a.args[0])}. You see {txt}.",
                               seen={a.args[0]: vis}, own_action=True)
        if a.verb == "place":
            obj, rec = a.args
            return Observation(ev.step, viewer, "You " + verb_phrase(world, a) + ".",
                               seen={rec: world.visible_objects(rec)}, own_action=True)
        if a.verb == "close":
            return Observation(ev.step, viewer, "You " + verb_phrase(world, a) + ".",
                               seen={a.args[0]: None}, own_action=True)
        if a.verb == "pick":
            return Observation(ev.step, viewer, "You " + verb_phrase(world, a) + ".", own_action=True,
                               held=a.args[0])
        return Observation(ev.step, viewer, "You " + verb_phrase(world, a) + ".", own_action=True)

    # Another agent's physical action: visible only if it happens in the viewer's room.
    vroom = world.agent_room[viewer]
    if a.verb == "goto":
        if ev.success and ev.room == vroom:
            return Observation(ev.step, viewer, f"Agent {ev.agent} enters {_the(vroom)}.")
        if ev.success and ev.from_room == vroom:
            return Observation(ev.step, viewer, f"Agent {ev.agent} leaves {_the(vroom)}.")
        return None
    if ev.room != vroom or a.verb in ("wait",):
        return None
    subj = f"Agent {ev.agent}"
    if not ev.success:
        return Observation(ev.step, viewer, f"{subj} tries to {verb_phrase(world, a)}, but it does not work.")
    seen: dict[str, list[str] | None] = {}
    if a.verb == "place":
        seen[a.args[1]] = world.visible_objects(a.args[1])
    elif a.verb == "open":
        seen[a.args[0]] = world.visible_objects(a.args[0])
    return Observation(ev.step, viewer, f"{subj} {verb_phrase(world, a, third_person=True)}.", seen=seen)
