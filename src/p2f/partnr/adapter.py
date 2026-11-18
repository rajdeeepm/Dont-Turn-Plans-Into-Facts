"""Stage 2 adapter: speech-act-aware dialogue for PARTNR / LLawCo planners.

Standalone (only needs `openai`), so it can be imported inside LLawCo's Python 3.9 Habitat
environment without the rest of `p2f`. It is the PARTNR counterpart of the Stage 1 layer:
PARTNR's world graph already integrates the agent's own observations, so here the layer
(i) parses each received message into a typed record and (ii) keeps a ledger of partner
commitments, requests and reports, then renders the dialogue for the planner with each
message's speech act and the list of plans that are NOT facts.

Usage inside LLawCo (see scripts/stage2/patch_llawco.py):
    annot = SpeechActDialogue.from_env()   # P2F_BASE_URL, P2F_MODEL
    text = annot.render(new_events, entity_names)
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

ACTS = ["report", "intention", "prediction", "request", "inference", "correction"]
LABEL = {
    "report": "COMPLETION REPORT (partner's claim; not verified by you)",
    "intention": "INTENTION (a plan; NOT done yet)",
    "prediction": "PREDICTION (a forecast; NOT a fact)",
    "request": "REQUEST (asks you to act; nothing done yet)",
    "inference": "HEDGED GUESS (uncertain)",
    "correction": "CORRECTION (overrides the partner's earlier statement)",
}

SYSTEM = """You analyze messages between two household robots cooperating on a rearrangement task.
For each message, identify the main speech act and the proposition it is about.
Act types: report (states as fact that an action was completed or a state holds), intention (the speaker
commits to doing something themselves), prediction (forecasts a future state without committing), request
(asks the listener to do something), inference (hedged guess), correction (revises the speaker's earlier
message). object/location: the object and receptacle the proposition is about ("none" if absent).
Answer with JSON only."""


def _schema(entities: list[str] | None) -> dict:
    ent = {"type": "string"} if not entities else {"type": "string", "enum": sorted(set(entities)) + ["none"]}
    return {"type": "object", "additionalProperties": False,
            "required": ["act_type", "object", "location", "corrects_previous"],
            "properties": {"act_type": {"type": "string", "enum": ACTS}, "object": ent, "location": ent,
                           "corrects_previous": {"type": "boolean"}}}


@dataclass
class LedgerEntry:
    step: int
    source: str
    text: str
    act: str
    object: str
    location: str
    status: str = "active"  # active | retracted


@dataclass
class SpeechActDialogue:
    base_url: str
    model: str
    api_key: str = "EMPTY"
    ledger: list[LedgerEntry] = field(default_factory=list)
    _client: object = None

    @classmethod
    def from_env(cls) -> "SpeechActDialogue":
        return cls(base_url=os.environ["P2F_BASE_URL"], model=os.environ["P2F_MODEL"],
                   api_key=os.environ.get("P2F_API_KEY", "EMPTY"))

    def _llm(self):
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI(base_url=self.base_url, api_key=self.api_key, timeout=120)
        return self._client

    def parse(self, source: str, text: str, entities: list[str] | None) -> dict:
        prev = [e.text for e in self.ledger if e.source == source][-4:]
        user = (f"Entities in the house: {', '.join(sorted(set(entities))) if entities else '(unknown)'}\n"
                f"Earlier messages from {source}: {json.dumps(prev)}\nNew message from {source}: \"{text}\"")
        try:
            r = self._llm().chat.completions.create(
                model=self.model, temperature=0, max_tokens=120, seed=0,
                messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                response_format={"type": "json_schema",
                                 "json_schema": {"name": "act", "schema": _schema(entities), "strict": True}},
                extra_body={"chat_template_kwargs": {"enable_thinking": False}})
            out = json.loads(r.choices[0].message.content)
        except Exception as e:  # never break the episode because of the annotator
            out = {"act_type": "report", "object": "none", "location": "none", "corrects_previous": False,
                   "_error": str(e)[:200]}
        if out.get("act_type") not in ACTS:
            out["act_type"] = "report"
        return out

    def add(self, step: int, source: str, text: str, entities: list[str] | None) -> LedgerEntry:
        rec = self.parse(source, text, entities)
        if rec.get("corrects_previous") or rec["act_type"] == "correction":
            for e in reversed(self.ledger):
                if e.source == source and e.status == "active" and e.object == rec.get("object"):
                    e.status = "retracted"
                    break
        entry = LedgerEntry(step, source, text, rec["act_type"], str(rec.get("object", "none")),
                            str(rec.get("location", "none")))
        # A report about an object fulfils the speaker's earlier plan about it.
        if entry.act == "report":
            for e in self.ledger:
                if e.source == source and e.object == entry.object and e.act in ("intention", "prediction") \
                        and e.status == "active":
                    e.status = "retracted"
        self.ledger.append(entry)
        return entry

    def render(self, events: list[dict], entities: list[str] | None = None) -> str:
        """events: [{'step', 'source', 'content'}] (LLawCo's speech_events_history entries)."""
        if not events:
            return "Empty."
        lines = []
        for ev in events:
            e = self.add(int(ev["step"]), str(ev["source"]), str(ev["content"]), entities)
            lines.append(f"Step {e.step}, {e.source}:\"\"{e.text}\"\"  [speech act: {LABEL[e.act]}]")
        pending = [e for e in self.ledger if e.status == "active" and e.act in ("intention", "prediction")]
        reqs = [e for e in self.ledger if e.status == "active" and e.act == "request"]
        reports = [e for e in self.ledger if e.status == "active" and e.act in ("report", "correction")]
        lines.append("Partner plans NOT yet done (do not treat as facts; if still pending when you are free, "
                     "ask or do it yourself): " + ("; ".join(f"{e.source}: {e.text}" for e in pending) or "none"))
        lines.append("Requests addressed to you: " + ("; ".join(f"{e.source}: {e.text}" for e in reqs) or "none"))
        lines.append("Partner reports you have not verified yourself (check before declaring the task done): "
                     + ("; ".join(f"{e.source}: {e.text}" for e in reports) or "none"))
        return "\n".join(lines)

    def reset(self) -> None:
        self.ledger.clear()
