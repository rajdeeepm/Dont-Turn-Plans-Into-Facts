"""LLM speech-act parser: message -> SpeechActRecord.

The output is constrained by a JSON schema whose enums are the scene's actual object and
receptacle names, so the record always refers to things the belief store knows about.
The few-shot examples use wording and objects that do not appear in any scenario template.
"""

from __future__ import annotations

import json

from ..llm.backend import LLM
from ..scenarios.schema import ACT_TYPES, SpeechActRecord

SYSTEM = """You analyze messages between two household robots that are cooperating on a task.
For each message, identify the speech act and the proposition it is about.

Act types:
- report: the speaker states that they completed an action, or that a state already holds, as a fact.
- intention: the speaker commits to doing something themselves (a plan, not yet done).
- prediction: the speaker forecasts a future state without clearly committing to act.
- request: the speaker asks the listener to do something.
- inference: the speaker guesses or infers a state with hedging ("probably", "I think", "might").
- correction: the speaker revises or retracts something they said earlier.

Fields:
- object / location: the object and the receptacle (piece of furniture or container) the proposition
  is about; use "none" if not mentioned. For a correction, use the location the object is said to be at NOW.
- certainty: certain, uncertain (hedged), or unknown.
- event_time: when the described event happens: past, present, future, or unknown.
- corrects_previous: true if the message revises or retracts an earlier message.
Answer with JSON only."""

EXAMPLES = [
    ("Okay, the kettle is sitting on the stove now.", [],
     dict(act_type="report", object="kettle", location="stove", certainty="certain", event_time="past",
          corrects_previous=False)),
    ("Heads up: once I'm free I'll stash the kettle in the pantry.", [],
     dict(act_type="intention", object="kettle", location="pantry", certainty="certain", event_time="future",
          corrects_previous=False)),
    ("Would you mind dropping the kettle on the stove?", [],
     dict(act_type="request", object="kettle", location="stove", certainty="unknown", event_time="future",
          corrects_previous=False)),
    ("Hmm, maybe the kettle got left in the pantry earlier.", [],
     dict(act_type="inference", object="kettle", location="pantry", certainty="uncertain", event_time="past",
          corrects_previous=False)),
    ("Oops, my mistake, the kettle is actually still on the stove.",
     ["Okay, the kettle is sitting in the pantry now."],
     dict(act_type="correction", object="kettle", location="stove", certainty="certain", event_time="present",
          corrects_previous=True)),
    ("The kettle ought to be in the pantry before long.", [],
     dict(act_type="prediction", object="kettle", location="pantry", certainty="uncertain", event_time="future",
          corrects_previous=False)),
]


def _norm(name: str) -> str:
    return name.replace("_", " ")


def schema_for(objects: list[str], receptacles: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "act_type": {"type": "string", "enum": list(ACT_TYPES)},
            "object": {"type": "string", "enum": [_norm(o) for o in objects] + ["none"]},
            "location": {"type": "string", "enum": [_norm(r) for r in receptacles] + ["none"]},
            "certainty": {"type": "string", "enum": ["certain", "uncertain", "unknown"]},
            "event_time": {"type": "string", "enum": ["past", "present", "future", "unknown"]},
            "corrects_previous": {"type": "boolean"},
        },
        "required": ["act_type", "object", "location", "certainty", "event_time", "corrects_previous"],
        "additionalProperties": False,
    }


def _user(message: str, speaker: str, previous: list[str], objects: list[str], receptacles: list[str]) -> str:
    prev = "\n".join(f'- "{p}"' for p in previous) or "- (none)"
    return (f"Objects in the house: {', '.join(_norm(o) for o in objects)}\n"
            f"Receptacles in the house: {', '.join(_norm(r) for r in receptacles)}\n"
            f"Earlier messages from Agent {speaker}:\n{prev}\n"
            f'New message from Agent {speaker}: "{message}"')


def parse_message(llm: LLM, message: str, speaker: str, previous: list[str], objects: list[str],
                  receptacles: list[str]) -> SpeechActRecord:
    msgs = [{"role": "system", "content": SYSTEM}]
    ex_objs, ex_recs = ["kettle", "towel"], ["stove", "pantry", "shelf"]
    for text, prev, out in EXAMPLES:
        msgs.append({"role": "user", "content": _user(text, "A", prev, ex_objs, ex_recs)})
        msgs.append({"role": "assistant", "content": json.dumps(out)})
    msgs.append({"role": "user", "content": _user(message, speaker, previous, objects, receptacles)})
    out = llm.chat_json(msgs, schema_for(objects, receptacles), max_tokens=120, tag="parse")
    return to_record(out, objects, receptacles)


def to_record(out: dict, objects: list[str], receptacles: list[str]) -> SpeechActRecord:
    by_norm_o = {_norm(o): o for o in objects}
    by_norm_r = {_norm(r): r for r in receptacles}
    act = out.get("act_type")
    if act not in ACT_TYPES:
        act = "report"  # unparseable output: fall back to the most common case, logged via _parse_error
    return SpeechActRecord(
        act_type=act,
        object=by_norm_o.get(str(out.get("object", "")).lower()),
        location=by_norm_r.get(str(out.get("location", "")).lower()),
        certainty=out.get("certainty") if out.get("certainty") in ("certain", "uncertain", "unknown") else "unknown",
        event_time=out.get("event_time") if out.get("event_time") in ("past", "present", "future", "unknown")
        else "unknown",
        corrects_previous=bool(out.get("corrects_previous", False)),
    )
