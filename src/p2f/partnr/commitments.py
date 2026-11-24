"""Stage 2, v5: grounded partner commitments for PARTNR-Dialog (decision-time, not message-time).

Diagnosis of v4 (adapter.SpeechActDialogue) on the 150 test episodes (see docs/partnr_dialog_v5.md):
in PARTNR-Dialog agents only talk during an opening negotiation, so the only speech acts are the division of
labour (partner intentions + requests to me). v4 typed each message once, when it arrived, and was silent
afterwards; the planner's later decisions (thousands of steps on) turn the partner's plan into a fact
("my partner said they would move the cushion -> Done[]") or into a guarantee (Wait[] until the replanning
budget runs out). v5 keeps the typed record but checks it against the agent's OWN world graph exactly when the
agent decides to stop or to keep waiting:

  * parse: a message may carry several acts ("I'll move the cushion. Could you move the toy?" =
    intention(cushion) + request(toy)); repeated negotiation turns update entries instead of duplicating them;
  * ground: a partner commitment is `observed` once the agent's world graph shows the object at the stated
    place, otherwise `unverified` (with the object's last known location, or "not seen");
  * gate Done[]: if a partner commitment is unverified, return evidence-bearing feedback instead of stopping;
  * gate Wait[]: after WAIT_STREAK consecutive waits on an unverified partner plan, say a plan is not a
    guarantee. Each gate fires at most MAX_GATES times per episode, so it cannot by itself exhaust the budget.

Standalone (python 3.9 + openai), imported inside LLawCo's Habitat env. Pure-python parts are unit-tested in
tests/test_commitments.py.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

try:  # same package when run from the repo; flat import when only this directory is on sys.path
    from .adapter import LABEL, PROTOCOL_FILLERS, same_entity
except ImportError:  # pragma: no cover
    from adapter import LABEL, PROTOCOL_FILLERS, same_entity  # type: ignore

ACTS = ["report", "intention", "prediction", "request", "inference", "correction"]
WAIT_STREAK = 3
MAX_GATES = 2

SYSTEM = """You analyze a message between two household robots that are dividing up a rearrangement task.
List every speech act in the message (a message can contain several), each with the object and the place it is
about. Act types: report (states as fact that something was done or holds now), intention (the SPEAKER commits to
doing it), prediction (forecasts a future state without committing), request (asks the LISTENER to do it),
inference (hedged guess), correction (revises the speaker's earlier message). object: the object to be moved or
changed; location: where it should end up (furniture and/or room), "none" if not stated.
Answer with JSON only."""

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["acts"],
          "properties": {"acts": {"type": "array", "minItems": 1, "maxItems": 4, "items": {
              "type": "object", "additionalProperties": False, "required": ["act_type", "object", "location"],
              "properties": {"act_type": {"type": "string", "enum": ACTS}, "object": {"type": "string"},
                             "location": {"type": "string"}}}}}}


@dataclass
class Commitment:
    step: int
    source: str
    text: str
    act: str
    object: str
    location: str
    status: str = "active"  # active | retracted


def parse_objects(descr: str) -> dict[str, str]:
    """LLawCo get_objects_descr text -> {object name: 'table_10 in living_room_1' | 'held by you' | ...}."""
    out = {}
    for line in str(descr).splitlines():
        if ":" in line:
            name, where = line.split(":", 1)
            out[name.strip()] = where.split(". States:")[0].strip()
    return out


def _norm(x: str) -> str:
    x = re.sub(r"_\d+\b", "", str(x).strip().lower()).replace("_", " ")
    return " ".join(re.sub(r"\b(the|a|an|on|in|of|to|onto|into|inside|top)\b", " ", x).split())


def place_matches(where: str, location: str) -> bool:
    """Does an observed place ('chair_28 in living_room_1') satisfy a stated target ('living room chair')?
    Every content word of the target must appear in the observed furniture+room (plural-insensitive)."""
    if not location or _norm(location) in ("", "none"):
        return False
    have = set(_norm(where).replace("s ", " ").split()) | set(_norm(where).split())
    want = [w.rstrip("s") if len(w) > 3 else w for w in _norm(location).split()]
    have |= {w.rstrip("s") if len(w) > 3 else w for w in have}
    return bool(want) and all(w in have for w in want)


@dataclass
class CommitmentTracker:
    base_url: str = ""
    model: str = ""
    api_key: str = "EMPTY"
    mode: str = "v5"  # v5 (grounded speech acts) | check (generic decision-time reminder, no speech acts)
    ledger: list = field(default_factory=list)
    gates: dict = field(default_factory=lambda: {"done": 0, "wait": 0})
    wait_streak: int = 0
    _client: object = None
    _last_block: str = ""

    @classmethod
    def from_env(cls, mode: str = "v5") -> "CommitmentTracker":
        return cls(base_url=os.environ.get("P2F_BASE_URL", ""), model=os.environ.get("P2F_MODEL", ""),
                   api_key=os.environ.get("P2F_API_KEY", "EMPTY"), mode=mode)

    # ---------------------------------------------------------------- parsing (message time)
    def _llm(self):
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI(base_url=self.base_url, api_key=self.api_key, timeout=120)
        return self._client

    def parse(self, source: str, text: str) -> list[dict]:
        prev = [e.text for e in self.ledger if e.source == source][-3:]
        user = f"Earlier messages from {source}: {json.dumps(prev)}\nNew message from {source}: \"{text}\""
        kw = {} if os.getenv("P2F_NO_TEMPLATE_KWARGS") else \
            {"extra_body": {"chat_template_kwargs": {"enable_thinking": False}}}
        try:
            r = self._llm().chat.completions.create(
                model=self.model, temperature=0, max_tokens=200, seed=0,
                messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                response_format={"type": "json_schema", "json_schema": {"name": "acts", "schema": SCHEMA,
                                                                        "strict": True}}, **kw)
            acts = json.loads(r.choices[0].message.content)["acts"]
        except Exception:  # never break the episode because of the annotator: keep the message, untyped
            acts = []
        return [a for a in acts if a.get("act_type") in ACTS][:4]

    def add(self, step: int, source: str, text: str, acts: list[dict]) -> list[Commitment]:
        new = []
        for a in acts:
            obj, loc, act = str(a.get("object", "none")), str(a.get("location", "none")), a["act_type"]
            if act == "correction":  # retract the speaker's latest active entry about the same object
                for e in reversed(self.ledger):
                    if e.source == source and e.status == "active" and same_entity(e.object, obj):
                        e.status = "retracted"
                        break
                act = "intention"  # the corrected content is the speaker's current plan
            # same speaker, same object: the newer statement replaces the older one (who does what may change
            # during the negotiation: "I'll take the cushion" -> "Could you take the cushion?")
            for e in self.ledger:
                if e.source == source and e.status == "active" and same_entity(e.object, obj):
                    e.status = "retracted"
            c = Commitment(step, source, text, act, obj, loc)
            self.ledger.append(c)
            new.append(c)
        return new

    def render(self, events: list[dict]) -> str:
        """Message-time rendering: each message with its act(s); one compact commitments block when it changed."""
        if not events:
            return "Empty."
        lines = []
        for ev in events:
            content = str(ev["content"])
            if content.strip().strip('"').lower().rstrip(".") in PROTOCOL_FILLERS:
                lines.append(f"Step {ev['step']}, {ev['source']}:\"\"{content}\"\"")
                continue
            if self.mode != "v5":
                lines.append(f"Step {ev['step']}, {ev['source']}:\"\"{content}\"\"")
                continue
            new = self.add(int(ev["step"]), str(ev["source"]), content, self.parse(str(ev["source"]), content))
            tags = "; ".join(f"{LABEL[c.act].split(' (')[0]}: {c.object}" for c in new) or "untyped"
            lines.append(f"Step {ev['step']}, {ev['source']}:\"\"{content}\"\"  [speech acts: {tags}]")
        block = self.block()
        if block and block != self._last_block:
            lines.append(block)
            self._last_block = block
        return "\n".join(lines)

    def partner_plans(self) -> list[Commitment]:
        return [e for e in self.ledger if e.status == "active" and e.act in ("intention", "prediction", "report")]

    def requests(self) -> list[Commitment]:
        return [e for e in self.ledger if e.status == "active" and e.act == "request"]

    def block(self) -> str:
        if self.mode != "v5" or not self.ledger:
            return ""
        p = "; ".join(f"{e.object}" + (f" -> {e.location}" if e.location.lower() != "none" else "")
                      for e in self.partner_plans()) or "none"
        r = "; ".join(f"{e.object}" + (f" -> {e.location}" if e.location.lower() != "none" else "")
                      for e in self.requests()) or "none"
        return (f"Division of labour so far. Partner said THEY would do: {p} (plans, not facts: count them as done "
                f"only when you see the result). Partner asked YOU to do: {r}.")

    # ---------------------------------------------------------------- grounding (decision time)
    def status(self, objects_descr: str) -> list[tuple[Commitment, bool, str]]:
        """For each partner plan: (commitment, observed_done, evidence)."""
        objs = parse_objects(objects_descr)
        out = []
        for c in self.partner_plans():
            seen = {n: w for n, w in objs.items() if same_entity(n, c.object)}
            done = any(place_matches(w, c.location) for w in seen.values())
            if seen:
                ev = "; ".join(f"{n} is {'held by' + w.split('held by')[1] if 'held by' in w else 'on ' + w}"
                               for n, w in list(seen.items())[:3])
            else:
                ev = f"you have not seen any {c.object} yet"
            out.append((c, done, ev))
        return out

    def on_decision(self, action: str, objects_descr: str) -> str | None:
        """action: the planner's chosen high-level action name ('Done', 'Wait', ...). Returns feedback that
        replaces the action (the planner replans), or None to let it run."""
        if action != "Wait":
            self.wait_streak = 0
        if action not in ("Done", "Wait"):
            return None
        if action == "Wait":
            self.wait_streak += 1
            if self.wait_streak < WAIT_STREAK or self.gates["wait"] >= MAX_GATES:
                return None
        kind = action.lower()
        if self.gates[kind] >= MAX_GATES:
            return None
        if self.mode == "check":  # control: same moments, generic text, no speech-act content
            self.gates[kind] += 1
            self.wait_streak = 0
            return GENERIC[kind]
        pending = [(c, ev) for c, done, ev in self.status(objects_descr) if not done]
        if not pending:
            return None
        self.gates[kind] += 1
        self.wait_streak = 0
        items = "\n".join(f"- partner said: \"{c.text.strip()[:160]}\" -> {c.object}"
                          f"{' to ' + c.location if c.location.lower() != 'none' else ''}: NOT observed done "
                          f"({ev})" for c, ev in pending[:3])
        if kind == "done":
            return ("Not finished yet. Your partner's plans are plans, not completed actions, and you have not "
                    f"observed these done:\n{items}\nGo and check, or do it yourself; call Done only when you "
                    "have seen every part of the task completed.")
        return (f"You have waited {WAIT_STREAK}+ turns for your partner's plan, which you have not observed being "
                f"carried out:\n{items}\nA plan is not a guarantee. Do not keep waiting: go and check, or do it "
                "yourself.")


GENERIC = {
    "done": "Before finishing: make sure every part of the task has actually been completed. Your partner's "
            "messages may be plans or unverified claims, not completed actions.",
    "wait": "You have been waiting for several turns. Your partner's messages may be plans, not guarantees; "
            "consider whether you should act yourself.",
}
