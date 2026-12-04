"""The full layer for PARTNR-Dialog: the robot counterpart of the simulator method (belief/update.py + summarize.py).

Differences from the simplified v4 (adapter.py): several acts per message; plans and requests are cleared when the robot
SEES them done; a fresh summary replaces the last one at every decision (it is never appended to the growing prompt);
the advice does not say "ask", because talking ends early. Messages themselves are shown unchanged.

Modes: full    typed acts + observation updates + advice        (the method)
       advice  same parser and observations, no act types + the same advice   (the key control)
       evu     LLawCo's stock prompt + Estimate-Verify-Update instructions
Python 3.9; only needs `openai` (through commitments.CommitmentTracker.parse).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

try:
    from .adapter import PROTOCOL_FILLERS
    from .commitments import (Commitment, CommitmentTracker, _norm, _sing, groundable, parse_objects, phrase_words,
                              place_matches, refers_to, split_objects)
except ImportError:  # pragma: no cover
    from adapter import PROTOCOL_FILLERS  # type: ignore
    from commitments import (Commitment, CommitmentTracker, _norm, _sing, groundable, parse_objects,  # type: ignore
                             phrase_words, place_matches, refers_to, split_objects)

VERSION = "full-4"  # full-2: acts that name no specific object are not listed (they can never be seen done)
# full-3 (roadmap Dec 3, section 2.1): instance ids kept; quantities; a search with a place needs the object there;
#   "unknown" is not labelled observed; only a correction or a newer plan/request replaces a plan (a guess does not);
#   a commitment once seen done stays done, and where the object is now is shown separately.
# full-4 (review 00): a target naming a furniture id needs that id; 'all' is not done while a matching object's place
#   is unknown; a search for N objects needs N found; plans/requests replace only plans of the same kind (a search plan
#   does not cancel a move plan); a timestamped memory of the robot's own sightings (kept when the map later says
#   'unknown'); negative evidence: a room the robot explored after a search request, without finding the object.
_ID = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)*_\d+\b")
_COUNT = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "both": 2, "pair": 2}
_ALL = {"all", "every", "each"}
REPLACES = {"intention": {"intention", "request", "prediction"}, "request": {"intention", "request", "prediction"},
            "prediction": {"prediction"}, "report": {"report"}, "inference": {"inference"}}  # correction: everything
SAME_KIND = {"intention", "request", "prediction"}  # these replace an older act only if it has the same kind


def ids(phrase: str) -> set:
    """Simulator instance ids named in a phrase ('cushion_2'), lower case."""
    return set(_ID.findall(str(phrase).lower()))


def matches(instance: str, phrase: str) -> bool:
    """A phrase that names instance ids matches only those instances; otherwise by name (refers_to)."""
    named = ids(phrase)
    return instance.lower() in named if named else refers_to(instance, phrase)


def wanted(phrase: str):
    """How many matching objects the phrase asks for: the named ids, a number, 'all' (a plural or 'all': every
    matching object the robot has seen, at least one; speakers use plurals loosely), or 1."""
    if ids(phrase):
        return len(ids(phrase))
    words = str(phrase).lower().replace("_", " ").split()
    for w in words:
        if w.isdigit():
            return int(w)
        if w in _COUNT:
            return _COUNT[w]
    content = [w for w in words if w not in ("the", "a", "an") and w not in _ALL]
    if any(w in _ALL for w in words) or (content and _sing(content[-1]) != content[-1]):
        return "all"
    return 1


def known(where: str) -> bool:
    return str(where).strip().lower() not in ("", "unknown", "none")


def place_ok(where: str, location: str) -> bool:
    """Like place_matches, but a target that names an instance id ('cabinet_2') needs that exact id."""
    named = ids(location)
    if not named:
        return place_matches(where, location)
    have = set(ids(where))
    rest = _ID.sub(" ", str(location).lower()).strip()
    return bool(named & have) and (not phrase_words(rest) or place_matches(where, rest))
MODES = ("full", "advice", "evu")
EVU = ("Before choosing the next action, reason in your Thought in three stages. ESTIMATE: what do you expect the current "
       "state of the task objects to be? VERIFY: check each expectation against your own observations; which are supported "
       "only by messages, and which did you see? UPDATE: state your revised beliefs, then choose the action.")
ADVICE = ("a plan may be delayed or never happen. Do not wait idly for it: if it is still pending once your own work is done, "
          "go and check, or do it yourself.")
ADVICE_ONLY = ("Guidance: a partner's statement may describe something already done, something it plans or predicts, something "
               "it asks you to do, a guess, or a correction; a plan or prediction is NOT a fact. Such " + ADVICE +
               " Anything you have not observed yourself is worth checking before you call Done.")


@dataclass
class FullBelief(CommitmentTracker):
    mode: str = "full"
    messages: list = field(default_factory=list)  # (step, source, text, objects)
    memory: dict = field(default_factory=dict)  # object -> {"where", "first", "last"}: the robot's own sightings
    explored: dict = field(default_factory=dict)  # room -> last step the robot explored it (own successful Explore)
    step: int = 0

    def note_explored(self, room: str, step: int) -> None:
        """Negative evidence: the robot explored this room at this step (whatever it did not see there is not there,
        as far as it can tell)."""
        self.explored[str(room)] = int(step)

    def observe(self, objs: dict, step: int) -> None:
        """Keep a timestamped memory of the robot's own sightings; a later 'unknown' does not erase the last one."""
        for n, w in objs.items():
            m = self.memory.setdefault(n, {"where": "", "first": None, "last": None})
            if known(w):
                if w != m["where"]:
                    m["first"] = step
                m["where"], m["last"] = w, step

    def add(self, step, source, text, acts):
        """A newer statement by the same speaker about the same object replaces an older one only if it is a
        correction, or a plan/request replacing a plan/request/prediction, or the same kind of claim (REPLACES): a
        guess does not cancel a plan. Acts of one message never replace each other. A correction is kept as an
        unverified claim."""
        new = []
        for a in acts:
            kind, act = str(a.get("kind", "move")), a["act_type"]
            for obj in split_objects(a.get("object", "none")):
                key = ids(obj) or set(phrase_words(obj))
                for e in self.ledger:
                    if e.source == source and e.status == "active" and key and \
                            (ids(e.object) or set(phrase_words(e.object))) == key and (e.step, e.text) != (step, text) \
                            and (act == "correction" or (e.act in REPLACES.get(act, ()) and
                                                         (act not in SAME_KIND or e.kind == kind))):
                        e.status = "retracted"
                c = Commitment(step, source, text, a["act_type"], obj, str(a.get("location", "none")),
                               kind=kind if kind in ("move", "search", "other") else "other")
                if not any((o.act, o.kind, set(phrase_words(o.object)), o.location) ==
                           (c.act, c.kind, key, c.location) for o in new):
                    self.ledger.append(c)
                    new.append(c)
        return new

    def ingest(self, events) -> str:
        """Take new messages; return LLawCo's own rendering, unchanged."""
        lines = []
        for ev in events:
            step, src, text = int(ev["step"]), str(ev["source"]), str(ev["content"])
            lines.append(f"Step {ev['step']}, {src}:\"\"{text}\"\"")
            if self.mode == "evu" or text.strip().strip('"').lower().rstrip(".") in PROTOCOL_FILLERS:
                continue
            new = self.add(step, src, text, self.parse(src, text))
            self.messages.append((step, src, text, [c.object for c in new]))
        return "\n".join(lines) if lines else "Empty."

    # ------------------------------------------------------------------ observation
    @staticmethod
    def observed_done(c: Commitment, objs: dict) -> bool:
        """The robot's own map shows it now. A move with a stated place needs the asked-for number of matching
        objects there ('all' or a plural: every matching object, none at an unknown place); a search needs that
        many matches seen (in the stated place, if any). Without a stated place a move cannot be confirmed."""
        match = [w for n, w in objs.items() if matches(n, c.object)]
        seen = [w for w in match if known(w)]
        has_place = str(c.location).strip().lower() not in ("", "none")
        n = wanted(c.object)
        if c.kind == "search":
            found = [w for w in seen if place_ok(w, c.location)] if has_place else seen
            return len(found) >= (1 if n == "all" else n)
        if not has_place:
            return False
        at = [w for w in seen if place_ok(w, c.location)]
        return (len(at) == len(match) and len(at) >= 1) if n == "all" else len(at) >= n

    def searched_not_found(self, c: Commitment) -> int | None:
        """Step at which the robot explored the searched room after the request without finding the object."""
        if c.kind != "search" or str(c.location).strip().lower() in ("", "none"):
            return None
        for room, s in self.explored.items():
            if s >= c.step and place_matches(room, c.location):
                return s
        return None

    @staticmethod
    def _what(c: Commitment) -> str:
        loc = "" if c.location.lower() in ("", "none") else c.location
        return f"look for {c.object}" + (f" in {loc}" if loc else "") if c.kind == "search" else \
            c.object + (f" -> {loc}" if loc else "")

    def summary(self, objects_descr: str, step: int | None = None) -> str:
        """The block shown at one decision. Empty until the partner has said something about an object."""
        if step is not None:
            self.step = int(step)
        objs = parse_objects(objects_descr)
        self.observe(objs, self.step)
        if self.mode == "evu":
            return EVU
        if not self.ledger and not self.messages:
            return ""
        places = {w for where in objs.values() for w in _norm(where.split("held by")[0]).split()} - \
                 {w for n in objs for w in _norm(n).split()}
        active = [c for c in self.ledger if c.status == "active"]
        named = [c for c in active if groundable(c.object, places)]
        lines = ["Memory of your own observations (they may be out of date):"]
        shown = {n: w for n, w in objs.items() if any(matches(n, c.object) for c in named)}
        def mem(n, w):
            m = self.memory.get(n, {})
            if known(w):
                return f"- {n}: {w}, OBSERVED by you" + (f" (seen at step {m['last']})" if m.get("last") is not None else "")
            if m.get("where"):
                return f"- {n}: last seen by you at {m['where']} (step {m['last']}); where it is now is unknown"
            return f"- {n}: location unknown (not observed)"
        lines += [mem(n, w) for n, w in sorted(shown.items())] or ["- none of the objects in the messages"]
        if self.mode == "advice":
            lines.append("Partner statements:")
            lines += [f"- step {s}: \"{t.strip()}\"" for s, _, t, _ in self.messages[-6:]] or ["- none"]
            return "\n".join(lines + [ADVICE_ONLY])
        active = named  # like the simulator, only specific objects are tracked; 'none', rooms and 'items' are not
        for c in active:  # once seen done, a commitment stays done (the object may move later: shown above)
            if not c.seen_done and self.observed_done(c, objs):
                c.seen_done = True
        done = {id(c): c.seen_done for c in active}

        searched = {id(c): self.searched_not_found(c) for c in active if not done[id(c)]}
        searched = {k: v for k, v in searched.items() if v is not None}

        def pick(*acts):
            return [c for c in active if c.act in acts and not done[id(c)] and id(c) not in searched]
        seen_done = [c for c in active if done[id(c)]]
        if seen_done:
            lines.append("Already done (you saw it): " + "; ".join(self._what(c) for c in seen_done))
        nf = [c for c in active if id(c) in searched]
        if nf:
            lines.append("Searched, not found (you explored there after it was said): " +
                         "; ".join(f"{self._what(c)} (step {searched[id(c)]})" for c in nf))
        plans = pick("intention", "prediction")
        lines.append("Partner plans NOT yet seen done (these are plans, not facts): " +
                     ("; ".join(self._what(c) for c in plans) or "none"))
        if plans:
            lines.append("  (" + ADVICE[0].upper() + ADVICE[1:] + ")")
        lines.append("Requests to you, not seen done: " + ("; ".join(self._what(c) for c in pick("request")) or "none"))
        claims = pick("report", "inference", "correction")
        if claims:
            lines.append("Partner claims you have not seen yourself (worth checking before you call Done): " +
                         "; ".join(f"{self._what(c)} ({'guess' if c.act == 'inference' else c.act})" for c in claims))
        return "Belief state (your best estimate; partner plans are NOT facts)\n" + "\n".join(lines)
