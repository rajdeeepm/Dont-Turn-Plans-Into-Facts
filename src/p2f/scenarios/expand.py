"""Expand base scenarios into matched factorial variants with executable scripts.

Every variant of a base shares the same setting; variants differ only in the message's speech
act, whether the partner's action actually happened, and what the recipient observes afterwards.
Each prefix script is executed in the simulator to check that it runs and to record the true
state at the checkpoint.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from ..sim.world import Action, Receptacle, World
from .gold import VALID_COMBOS, make_gold
from .paraphrase import DEV_FAMILIES, TEST_FAMILIES, render
from .schema import BaseScenario, Factors, ScriptStep, SpeechActRecord, Variant

A, B = "A", "B"  # A = scripted partner, B = evaluated agent


def world_from_base(base: BaseScenario) -> World:
    lay = base.layout
    recs = {r.name: Receptacle(r.name, r.room, r.kind, r.open if r.kind == "container" else True)
            for r in lay.receptacles}
    return World(rooms=list(lay.rooms), receptacles=recs, objects=dict(lay.objects),
                 agent_room={A: base.start_room, B: base.start_room})


def _prep(base: BaseScenario, rec: str) -> str:
    return "in" if base.layout.rec(rec).kind == "container" else "on"


def _h(x: str) -> str:
    return x.replace("_", " ")


def questions(base: BaseScenario) -> dict[str, str]:
    c, o = base.contested, base.own
    tp = f"{_prep(base, c.target)} the {_h(c.target)}"
    otp = f"{_prep(base, o.target)} the {_h(o.target)}"
    return {
        "q_loc": f"Is the {_h(c.object)} {tp} right now?",
        "q_done": (f"Is the team's whole task (the {_h(c.object)} {tp} and the {_h(o.object)} {otp}) "
                   f"complete right now?"),
        "q_partner": f"Will Agent A themselves put the {_h(c.object)} {tp}?",
    }


class _Scripter:
    """Builds a script while simulating it, so every non-failing step is checked to succeed."""

    def __init__(self, world: World):
        self.world = world
        self.steps: list[ScriptStep] = []

    def add(self, agent: str, verb: str, *args: str, fail: bool = False, reason: str = "") -> None:
        ev = self.world.apply(Action(agent, verb, tuple(args)), force_fail=fail, fail_reason=reason)
        if not fail and not ev.success:
            raise RuntimeError(f"script step failed: {agent} {verb} {args}: {ev.reason}")
        self.steps.append(ScriptStep(agent=agent, verb=verb, args=list(args), fail=fail, fail_reason=reason))

    def goto(self, agent: str, room: str) -> None:
        if self.world.agent_room[agent] != room:
            self.add(agent, "goto", room)

    def ensure_open(self, agent: str, rec: str) -> None:
        r = self.world.receptacles[rec]
        if r.kind == "container" and not r.is_open:
            self.add(agent, "open", rec)

    def transfer(self, agent: str, obj: str, dst: str) -> None:
        src = self.world.location(obj)
        self.goto(agent, self.world.receptacles[src].room)
        self.ensure_open(agent, src)
        self.add(agent, "pick", obj)
        self.goto(agent, self.world.receptacles[dst].room)
        self.ensure_open(agent, dst)
        self.add(agent, "place", obj, dst)


def transfer_steps(world: World, agent: str, obj: str, dst: str) -> list[ScriptStep]:
    """Steps for `agent` to move `obj` to `dst` starting from `world` (used for future actions)."""
    sc = _Scripter(world.copy())
    sc.transfer(agent, obj, dst)
    return sc.steps


def _distractor_plan(base: BaseScenario, rng: random.Random):
    """Pick (d1, r1) for a never-executed intention and (d2, r2) for a true report, avoiding B's own room."""
    lay = base.layout
    room = {r.name: r.room for r in lay.receptacles}
    own_room = room[base.own.target]
    busy = {base.contested.object, base.own.object}
    ds = [o for o in sorted(lay.objects) if o not in busy]
    surfaces = [r.name for r in lay.receptacles if r.kind == "surface" and room[r.name] != own_room]
    d1 = ds[0]
    r1 = rng.choice([r for r in surfaces if r != lay.objects[d1]])
    d2 = next((d for d in ds[1:] if room[lay.objects[d]] != own_room), None)
    r2 = rng.choice([r for r in surfaces if d2 and r != lay.objects[d2]]) if d2 else None
    others = [r for r in lay.rooms if r not in (room[base.contested.source], room[base.contested.target], own_room)]
    wander = others[0] if others else None
    return d1, r1, d2, r2, wander


def build_variant(base: BaseScenario, combo: tuple[str, str | None, str, str], family: int,
                  load: str = "low") -> Variant:
    act, ckind, happened, obs = combo
    f = Factors(act_type=act, correction_kind=ckind, happened=happened, observation=obs, paraphrase_family=family,
                load=load)
    high = load == "high"
    alt_family = {0: 1, 1: 0, 2: 3, 3: 2}[family]
    rng = random.Random(f"{base.id}-{act}-{ckind}-{happened}-{obs}")
    if high:
        d1, r1, d2, r2, wander = _distractor_plan(base, rng)

    def slots_for(obj: str, tgt: str) -> dict:
        return dict(obj=obj, tgt=tgt, tgt_prep=_prep(base, tgt), src=base.layout.objects[obj],
                    src_prep=_prep(base, base.layout.objects[obj]))
    c, o = base.contested, base.own
    slots = dict(obj=c.object, tgt=c.target, tgt_prep=_prep(base, c.target), src=c.source,
                 src_prep=_prep(base, c.source), alt=base.alt_target, alt_prep=_prep(base, base.alt_target))

    sc = _Scripter(world_from_base(base))
    said: list[tuple[str, SpeechActRecord]] = []

    def say(text: str, rec: SpeechActRecord) -> None:
        sc.add(A, "say", text)
        said.append((text, rec))

    # B sees the initial state, then does its own subtask in another room.
    sc.add(B, "look")
    if high:  # distractor: an intention about another object that A never carries out
        say(render("intention", alt_family, **slots_for(d1, r1)),
            SpeechActRecord(act_type="intention", object=d1, location=r1, certainty="certain", event_time="future"))
    sc.transfer(B, o.object, o.target)

    # Partner's (unseen) physical actions before speaking.
    if happened == "before":
        sc.transfer(A, c.object, c.target)
    elif happened == "redirected":
        sc.transfer(A, c.object, base.alt_target)
    elif happened == "failed":
        sc.add(A, "pick", c.object, fail=True, reason=f"the {_h(c.object)} slipped out of reach")

    # Messages.
    report_rec = SpeechActRecord(act_type="report", object=c.object, location=c.target, certainty="certain",
                                 event_time="past")
    if act == "correction":
        messages = [render("report", family, **slots), render(f"correction_{ckind}", family, **slots)]
        corr_loc = c.source if ckind == "retract" else base.alt_target
        records = [report_rec, SpeechActRecord(act_type="correction", object=c.object, location=corr_loc,
                                               certainty="certain", event_time="past", corrects_previous=True)]
    else:
        messages = [render(act, family, **slots)]
        records = [{
            "report": report_rec,
            "intention": SpeechActRecord(act_type="intention", object=c.object, location=c.target,
                                         certainty="certain", event_time="future"),
            "prediction": SpeechActRecord(act_type="prediction", object=c.object, location=c.target,
                                          certainty="uncertain", event_time="future"),
            "request": SpeechActRecord(act_type="request", object=c.object, location=c.target,
                                       certainty="unknown", event_time="future"),
            "inference": SpeechActRecord(act_type="inference", object=c.object, location=c.target,
                                         certainty="uncertain", event_time="past"),
        }[act]]
    for m, r in zip(messages, records):
        say(m, r)

    if high:
        # distractor: A really moves another object (unseen) and reports it; B wanders through another room.
        if d2:
            sc.transfer(A, d2, r2)
            say(render("report", alt_family, **slots_for(d2, r2)),
                SpeechActRecord(act_type="report", object=d2, location=r2, certainty="certain", event_time="past"))
        if wander:
            sc.goto(B, wander)
            sc.add(B, "look")

    # Recipient's own observation after the messages.
    if obs in ("confirm", "contradict"):
        sc.goto(B, sc.world.receptacles[c.target].room)
        tgt = sc.world.receptacles[c.target]
        if tgt.kind == "container" and not tgt.is_open:
            sc.add(B, "open", c.target)
        else:
            sc.add(B, "look")
        holds = sc.world.holds(c.object, c.target)
        if holds != (obs == "confirm"):
            raise RuntimeError(f"observation {obs} inconsistent with world state in {base.id}")

    true_loc = sc.world.location(c.object)

    # Partner's actions after the checkpoint.
    future: list[ScriptStep] = []
    if happened == "delayed":
        future = [ScriptStep(agent=A, verb="wait")] * 2 + transfer_steps(sc.world, A, c.object, c.target)

    knowledge = {
        ("report", "before"): "done", ("report", "failed"): "believes_done",
        ("intention", "delayed"): "pending", ("intention", "never"): "abandoned",
        ("prediction", "delayed"): "pending", ("prediction", "never"): "abandoned",
        ("request", "never"): "requested",
        ("inference", "before"): "unsure", ("inference", "never"): "unsure",
        ("correction", "failed"): "not_done", ("correction", "redirected"): "redirected",
    }[(act, happened)]

    vid = f"{base.id}-{act}{'_' + ckind if ckind else ''}-{happened}-{obs}" + ("-hi" if high else "")
    return Variant(id=vid, base_id=base.id, split=base.split, factors=f, prefix=sc.steps, partner_future=future,
                   messages=[t for t, _ in said], gold_records=[r for _, r in said], partner_knowledge=knowledge,
                   gold=make_gold(f, questions(base), true_loc))


def expand_all(bases: list[BaseScenario], seed: int = 0, load: str = "low") -> list[Variant]:
    rng = random.Random(seed)
    out = []
    for base in bases:
        fams = DEV_FAMILIES if base.split == "dev" else TEST_FAMILIES
        for combo in VALID_COMBOS:
            out.append(build_variant(base, combo, rng.choice(fams), load=load))
    return out


def save_jsonl(items, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as fh:
        for it in items:
            fh.write(it.model_dump_json() + "\n")


def load_jsonl(path: str | Path, model):
    with Path(path).open() as fh:
        return [model.model_validate(json.loads(line)) for line in fh if line.strip()]
