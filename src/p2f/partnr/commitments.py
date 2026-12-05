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
KINDS = ["move", "search", "other"]
# words that never name a groundable object (vague references, rooms, furniture): such entries stay in the record
# shown to the planner but are never used as evidence for a gate
GENERIC = {"item", "items", "object", "objects", "thing", "things", "them", "it", "they", "these", "those", "all",
           "everything", "rest", "other", "others", "stuff", "task", "tasks", "finding", "findings", "confirmation",
           "target", "remaining", "area", "areas", "room", "rooms", "none", "unknown", "update", "help", "result"}
PLACES = {"bedroom", "bathroom", "kitchen", "living", "dining", "hallway", "entryway", "closet", "office", "laundry",
          "porch", "garage", "lobby", "toilet", "rec", "room", "table", "chair", "bed", "couch", "sofa", "counter",
          "cabinet", "shelf", "shelves", "chest", "drawer", "drawers", "stool", "bench", "desk", "fridge", "sink",
          "stand", "nightstand", "bedside", "wardrobe", "dresser", "floor", "tv", "unit", "ottoman", "armchair",
          "washer", "dryer", "dishwasher", "oven", "microwave", "bookshelf", "coffee", "side", "island"}
VERSION = "v5.2"  # v5.2: plural/category-aware object matching (refers_to)
WAIT_STREAK = 3
MAX_GATES = 2

SYSTEM = """You analyze a message between two household robots that are dividing up a rearrangement task.
List every speech act in the message (a message can contain several). Use ONE entry per object: "the kettle and
the potato" is two entries. Act types: report (states as fact that something was done or holds now), intention
(the SPEAKER commits to doing it), prediction (forecasts a future state without committing), request (asks the
LISTENER to do it), inference (hedged guess), correction (revises the speaker's earlier message).
kind: "move" (pick up / bring / put an object somewhere), "search" (look for / find / explore / check), "other".
object: the movable household object the act is about (not a room or a piece of furniture); "none" if no object
is named. location: where the object should end up (furniture and/or room) for a move, otherwise the area to
search; "none" if not stated. Answer with JSON only."""

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["acts"],
          "properties": {"acts": {"type": "array", "items": {
              "type": "object", "additionalProperties": False, "required": ["act_type", "kind", "object", "location"],
              "properties": {"act_type": {"type": "string", "enum": ACTS}, "kind": {"type": "string", "enum": KINDS},
                             "object": {"type": "string"},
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
    kind: str = "move"
    seen_done: bool = False  # full-3: the robot once saw it done; kept even if the object later moves or is lost
    before: dict = field(default_factory=dict)  # full-5: where the robot last saw matching objects when this was said
    already: bool = False  # full-5: the target already held when it was said (not evidence that anyone acted)
    unmoved: bool = False  # full-8: at the target when first seen, never seen anywhere else after it was said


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


_NUM = {"one", "two", "three", "four", "five", "six", "both", "all", "some", "any", "other", "remaining", "each"}


def _sing(w: str) -> str:
    if len(w) > 3 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith(("ches", "shes", "sses", "xes")):
        return w[:-2]
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def phrase_words(phrase: str) -> list[str]:
    """'the two toy foods' -> ['toy', 'food']: content words, singular, no articles / quantifiers / digits."""
    return [_sing(w) for w in _norm(phrase).split() if w not in _NUM and not w.isdigit()]


def refers_to(instance: str, phrase: str) -> bool:
    """Does a simulator instance ('toy_food_1', 'toy_bee_2') fit a dialogue phrase ('the two toy foods', 'bees',
    'toys')? Every content word of the phrase must occur in the instance name, except that a lone category word
    may match the instance's first word ('toys' ~ toy_food_1)."""
    have = [_sing(w) for w in _norm(instance).split() if not w.isdigit()]
    want = phrase_words(phrase)
    if not want or not have:
        return False
    return all(w in have for w in want) or (len(want) == 1 and want[0] == have[0])


def split_objects(obj: str) -> list[str]:
    """'kettle, potato, and spatula' -> ['kettle', 'potato', 'spatula'] (the parser is asked for one object per act,
    but small planners still return lists)."""
    parts = [p.strip() for p in re.split(r",|\band\b|&|/|\bplus\b", str(obj)) if p.strip()]
    return parts or [str(obj)]


def groundable(obj: str, places: set[str] = frozenset()) -> bool:
    """A specific movable object (not a vague reference, a room or a piece of furniture)."""
    words = [w for w in _norm(obj).split() if not w.isdigit()]
    words = [w for w in words if w not in GENERIC]
    return bool(words) and not all(w in PLACES or w in places or w.rstrip("s") in PLACES for w in words)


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
    mode: str = "v5"  # v5 (grounded speech acts) | v5gate (same gate, messages parsed silently: the planner sees
    #                   LLawCo's stock dialogue) | check (generic decision-time reminder, no speech acts)
    ledger: list = field(default_factory=list)
    gates: dict = field(default_factory=lambda: {"done": 0, "wait": 0})
    wait_streak: int = 0
    _client: object = None
    _last_block: str = ""

    @classmethod
    def from_env(cls, mode: str = "v5") -> "CommitmentTracker":
        print(f"[p2f] commitments {VERSION} ({__file__}) mode={mode}")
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
                model=self.model, temperature=0, max_tokens=int(os.getenv("P2F_PARSE_MAX_TOKENS", "512")), seed=0,
                messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                response_format={"type": "json_schema", "json_schema": {"name": "acts", "schema": SCHEMA,
                                                                        "strict": True}}, **kw)
            if getattr(r.choices[0], "finish_reason", None) == "length":
                print(f"[p2f] parse cut off: {text[:80]!r}", flush=True)
            acts = json.loads(r.choices[0].message.content)["acts"]
            if not isinstance(acts, list):
                raise ValueError(f"acts is {type(acts).__name__}")
        except Exception as e:  # never break the episode because of the annotator: keep the message, untyped
            print(f"[p2f] parse error {type(e).__name__}: {str(e)[:120]!r} for {text[:80]!r}", flush=True)
            acts = []
        kept = [a for a in acts if isinstance(a, dict) and a.get("act_type") in ACTS][:6]
        if not kept:
            print(f"[p2f] parse empty for {text[:80]!r}", flush=True)
        return kept

    def add(self, step: int, source: str, text: str, acts: list[dict]) -> list[Commitment]:
        new = []
        for a in acts:
            loc, act, kind = str(a.get("location", "none")), a["act_type"], str(a.get("kind", "move"))
            for obj in split_objects(a.get("object", "none")):
                if act == "correction":  # retract the speaker's latest active entry about the same object
                    for e in reversed(self.ledger):
                        if e.source == source and e.status == "active" and same_entity(e.object, obj):
                            e.status = "retracted"
                            break
                    act = "intention"  # the corrected content is the speaker's current plan
                # same speaker, same object, EARLIER message: the newer statement replaces the older one (who does
                # what may change during the negotiation: "I'll take the cushion" -> "Could you take the cushion?").
                # Acts of the same message do not replace each other ("I'll search the living room for the toy,
                # you check the bedroom for it" is an intention and a request).
                for e in self.ledger:
                    if e.source == source and e.status == "active" and same_entity(e.object, obj) and \
                            not (e.step == step and e.text == text):
                        e.status = "retracted"
                c = Commitment(step, source, text, act, obj, loc, kind=kind if kind in KINDS else "move")
                if any(o.status == "active" and o.step == step and o.text == text and o.act == c.act and
                       same_entity(o.object, obj) for o in new):
                    continue  # the parser repeated itself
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
            if self.mode not in ("v5", "v5gate"):
                lines.append(f"Step {ev['step']}, {ev['source']}:\"\"{content}\"\"")
                continue
            new = self.add(int(ev["step"]), str(ev["source"]), content, self.parse(str(ev["source"]), content))
            if self.mode == "v5gate":  # ledger only; the planner's dialogue text is unchanged
                lines.append(f"Step {ev['step']}, {ev['source']}:\"\"{content}\"\"")
                continue
            tags = "; ".join(f"{LABEL[c.act].split(' (')[0]}{' (search)' if c.kind == 'search' else ''}: {c.object}"
                         for c in new) or "untyped"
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

    @staticmethod
    def _show(e: Commitment) -> str:
        if e.kind == "search":
            return f"look for {e.object}" + (f" in {e.location}" if e.location.lower() != "none" else "")
        return e.object + (f" -> {e.location}" if e.location.lower() != "none" else "")

    def block(self) -> str:
        if self.mode != "v5" or not self.ledger:
            return ""
        p = "; ".join(self._show(e) for e in self.partner_plans()) or "none"
        r = "; ".join(self._show(e) for e in self.requests()) or "none"
        return (f"Division of labour so far. Partner said THEY would do: {p} (plans, not facts: count them as done "
                f"only when you see the result). Partner asked YOU to do: {r}.")

    # ---------------------------------------------------------------- grounding (decision time)
    def status(self, objects_descr: str, entries: list[Commitment] | None = None
               ) -> list[tuple[Commitment, bool, str]]:
        """For each groundable entry (default: partner plans): (commitment, observed_done, evidence).
        move with a destination -> done once the object is seen there; search, or no destination -> done once the
        object has been seen at all. Vague references, rooms and furniture are not groundable and are skipped."""
        objs = parse_objects(objects_descr)
        places = {w for where in objs.values() for w in _norm(where.split("held by")[0]).split()}
        out, seen_keys = [], set()
        for c in (self.partner_plans() if entries is None else entries):
            if not groundable(c.object, places - {w for n in objs for w in _norm(n).split()}):
                continue
            key = (_norm(c.object), c.act == "request")
            if key in seen_keys:
                continue
            seen_keys.add(key)
            seen = {n: w for n, w in objs.items() if refers_to(n, c.object)}
            if c.kind == "move" and c.location.lower() not in ("", "none"):
                done = any(place_matches(w, c.location) for w in seen.values())
            else:
                done = bool(seen)
            if seen:
                ev = "; ".join(f"{n} is {'held by' + w.split('held by')[1] if 'held by' in w else 'on ' + w}"
                               for n, w in list(seen.items())[:3])
            else:
                ev = f"you have not seen any {' '.join(phrase_words(c.object)) or c.object} yet"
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
            return GENERIC_TEXT[kind]
        pending = [(c, ev) for c, done, ev in self.status(objects_descr) if not done]
        owed = [(c, ev) for c, done, ev in self.status(objects_descr, self.requests()) if not done]
        if not pending and not owed:
            return None
        self.gates[kind] += 1
        self.wait_streak = 0
        items = "\n".join(f"- partner said: \"{c.text.strip()[:160]}\" -> {self._show(c)}: NOT observed done "
                          f"({ev})" for c, ev in pending[:3])
        todo = "\n".join(f"- partner asked YOU: \"{c.text.strip()[:160]}\" -> {self._show(c)}: NOT observed done "
                         f"({ev})" for c, ev in owed[:3])
        body = "\n".join(x for x in (items, todo) if x)
        if kind == "done":
            return ("Not finished yet. Your partner's plans are plans, not completed actions, and requests to you "
                    f"are yours to do. You have not observed these done:\n{body}\nGo and check, or do it yourself; "
                    "call Done only when you have seen every part of the task completed.")
        return (f"You have waited {WAIT_STREAK}+ turns, but you have not observed these carried out:\n{body}\n"
                "A plan is not a guarantee. Do not keep waiting: go and check, or do it yourself.")


GENERIC_TEXT = {
    "done": "Before finishing: make sure every part of the task has actually been completed. Your partner's "
            "messages may be plans or unverified claims, not completed actions.",
    "wait": "You have been waiting for several turns. Your partner's messages may be plans, not guarantees; "
            "consider whether you should act yourself.",
}
