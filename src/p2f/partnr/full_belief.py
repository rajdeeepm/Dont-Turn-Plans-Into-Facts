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

from dataclasses import dataclass, field

try:
    from .adapter import PROTOCOL_FILLERS
    from .commitments import (Commitment, CommitmentTracker, _norm, groundable, parse_objects, phrase_words, place_matches,
                              refers_to, split_objects)
except ImportError:  # pragma: no cover
    from adapter import PROTOCOL_FILLERS  # type: ignore
    from commitments import (Commitment, CommitmentTracker, _norm, groundable, parse_objects,  # type: ignore
                             phrase_words, place_matches, refers_to, split_objects)

VERSION = "full-2"  # full-2: acts that name no specific object are not listed (they can never be seen done)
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

    def add(self, step, source, text, acts):
        """A newer statement by the same speaker about the same object replaces the older one; acts of one message
        never replace each other. A correction removes the old statement and is kept as an unverified claim."""
        new = []
        for a in acts:
            kind = str(a.get("kind", "move"))
            for obj in split_objects(a.get("object", "none")):
                key = set(phrase_words(obj))
                for e in self.ledger:
                    if e.source == source and e.status == "active" and key and set(phrase_words(e.object)) == key \
                            and (e.step, e.text) != (step, text):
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
        """The robot's own map shows it: a move with a stated place needs the object there; a search needs it found.
        Without a stated place a move cannot be confirmed, so it stays pending."""
        seen = [w for n, w in objs.items() if refers_to(n, c.object)]
        if c.kind == "search":
            return bool(seen)
        return any(place_matches(w, c.location) for w in seen)

    @staticmethod
    def _what(c: Commitment) -> str:
        loc = "" if c.location.lower() in ("", "none") else c.location
        return f"look for {c.object}" + (f" in {loc}" if loc else "") if c.kind == "search" else \
            c.object + (f" -> {loc}" if loc else "")

    def summary(self, objects_descr: str) -> str:
        """The block shown at one decision. Empty until the partner has said something about an object."""
        if self.mode == "evu":
            return EVU
        if not self.ledger and not self.messages:
            return ""
        objs = parse_objects(objects_descr)
        places = {w for where in objs.values() for w in _norm(where.split("held by")[0]).split()} - \
                 {w for n in objs for w in _norm(n).split()}
        active = [c for c in self.ledger if c.status == "active"]
        named = [c for c in active if groundable(c.object, places)]
        lines = ["Memory of your own observations (they may be out of date):"]
        shown = {n: w for n, w in objs.items() if any(refers_to(n, c.object) for c in named)}
        lines += [f"- {n}: {w}, OBSERVED by you" for n, w in sorted(shown.items())] or ["- none of the objects in the messages"]
        if self.mode == "advice":
            lines.append("Partner statements:")
            lines += [f"- step {s}: \"{t.strip()}\"" for s, _, t, _ in self.messages[-6:]] or ["- none"]
            return "\n".join(lines + [ADVICE_ONLY])
        active = named  # like the simulator, only specific objects are tracked; 'none', rooms and 'items' are not
        done = {id(c): self.observed_done(c, objs) for c in active}

        def pick(*acts):
            return [c for c in active if c.act in acts and not done[id(c)]]
        seen_done = [c for c in active if done[id(c)]]
        if seen_done:
            lines.append("Already done (you saw it): " + "; ".join(self._what(c) for c in seen_done))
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
