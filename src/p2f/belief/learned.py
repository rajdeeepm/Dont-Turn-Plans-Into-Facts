"""Learned belief tracker ("ours_learned"): one trained model replaces parser + update rules.

Input: the current typed belief state + one partner message. Output: the state change, as JSON:

    {"world": [{"object": o, "location": r | "unknown", "status": s}, ...],   # world beliefs it changes
     "new_record": {"kind": k, "object": o | "none", "location": r | "none", "status": s},
     "record_updates": [{"id": "r3", "status": s}, ...]}                         # earlier records it changes

Training targets are the exact changes the hand-written rules make when given gold speech acts
(`make_tracker_data.py`), on freshly generated training scenarios; the learned model must read the raw
message text, so it learns act interpretation and the update rules jointly. Own observations stay
deterministic (`update.observe` / `update.hold`), exactly as in `ours`, and the result is rendered by
the same `summarize`, so the planner sees the same kind of belief summary.
"""

from __future__ import annotations

import json
import re

from ..llm.backend import LLM
from .store import BeliefState, PartnerRecord, WorldBelief

WORLD_STATUSES = ("reported", "inferred", "corrected")  # the statuses a message can set
RECORD_STATUSES = ("active", "pending", "fulfilled", "contradicted", "retracted")
KINDS = ("intention", "prediction", "request", "report", "inference", "correction")

SYSTEM = """You update a household robot's belief state after it receives a message from its partner robot.
The belief state has world beliefs (object -> location, status, source, step) and partner records
(earlier messages, each with an id, kind and status). Decide what the new message does and output ONLY
the changes it causes, as JSON with keys "world", "new_record" and "record_updates"."""


def _h(x: str | None) -> str:
    return "none" if x is None else x.replace("_", " ")


def serialize_state(state: BeliefState) -> dict:
    world = {_h(o): [_h(b.location) if b.location else "unknown", b.status, b.source, b.step]
             for o, b in sorted(state.world.items())}
    records = [[f"r{i}", r.kind, r.speaker, _h(r.object), _h(r.location), r.step, r.status, r.text]
               for i, r in enumerate(state.partner)]
    return {"world": world, "records": records}


def user_prompt(state: BeliefState, speaker: str, step: int, text: str, objects: list[str],
                receptacles: list[str]) -> str:
    return (f"Objects: {', '.join(_h(o) for o in objects)}\n"
            f"Receptacles: {', '.join(_h(r) for r in receptacles)}\n"
            f"Belief state: {json.dumps(serialize_state(state), separators=(',', ':'))}\n"
            f"New message from Agent {speaker} at step {step}: \"{text}\"")


def delta(before: dict, after: BeliefState) -> dict:
    """The change from a serialized state `before` to `after` (after one apply_message)."""
    a = serialize_state(after)
    world = [{"object": o, "location": v[0], "status": v[1]} for o, v in a["world"].items()
             if before["world"].get(o, [None, None])[:2] != v[:2]]
    n_old = len(before["records"])
    new = a["records"][n_old:]
    new_record = ({"kind": new[0][1], "object": new[0][3], "location": new[0][4], "status": new[0][6]}
                  if new else None)
    updates = [{"id": r[0], "status": r[6]} for r, old in zip(a["records"][:n_old], before["records"])
               if r[6] != old[6]]
    return {"world": world, "new_record": new_record, "record_updates": updates}


def _extract(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object")
    return json.loads(m.group(0))


def apply_delta(state: BeliefState, d: dict, speaker: str, step: int, text: str, objects: list[str],
                receptacles: list[str]) -> None:
    """Apply a predicted change, ignoring anything that names an unknown entity or status."""
    by_o = {_h(o): o for o in objects}
    by_r = {_h(r): r for r in receptacles}
    for w in d.get("world") or []:
        obj = by_o.get(str(w.get("object", "")).strip().lower())
        status = w.get("status")
        if obj is None or status not in WORLD_STATUSES:
            continue
        loc = by_r.get(str(w.get("location", "")).strip().lower())  # "unknown" -> None (location retracted)
        prev = state.world.get(obj)
        state.world[obj] = WorldBelief(obj, loc, status, speaker, step,
                                       absent_from=prev.absent_from if prev else {},
                                       last_observed=prev.last_observed if prev else None)
    for u in d.get("record_updates") or []:
        m = re.fullmatch(r"r(\d+)", str(u.get("id", "")))
        if m and int(m.group(1)) < len(state.partner) and u.get("status") in RECORD_STATUSES:
            state.partner[int(m.group(1))].status = u["status"]
    nr = d.get("new_record")
    if isinstance(nr, dict) and nr.get("kind") in KINDS:
        status = nr.get("status") if nr.get("status") in RECORD_STATUSES else "active"
        state.partner.append(PartnerRecord(nr["kind"], speaker, by_o.get(str(nr.get("object", "")).lower()),
                                           by_r.get(str(nr.get("location", "")).lower()), step, text, status))
    state.log.append(f"[{step}] learned update: {json.dumps(d)[:200]}")


def learned_update(llm: LLM, state: BeliefState, speaker: str, step: int, text: str, objects: list[str],
                   receptacles: list[str]) -> dict:
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": user_prompt(state, speaker, step, text, objects, receptacles)}]
    out = llm.chat_json(msgs, TRACKER_SCHEMA, max_tokens=400, tag="track")
    out.pop("_usage", None)
    apply_delta(state, out, speaker, step, text, objects, receptacles)
    return out


TRACKER_SCHEMA = {  # used only for cache keys / guided decoding; the fine-tuned model emits it directly
    "type": "object",
    "properties": {"world": {"type": "array"}, "new_record": {}, "record_updates": {"type": "array"}},
    "required": ["world", "new_record", "record_updates"],
}
