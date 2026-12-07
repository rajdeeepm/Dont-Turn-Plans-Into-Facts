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

import json
import os
import re
from dataclasses import dataclass, field

try:
    from .adapter import PROTOCOL_FILLERS
    from .commitments import (PLACES, Commitment, CommitmentTracker, _norm, _sing, groundable, parse_objects, phrase_words,
                              place_matches, refers_to, split_objects)
except ImportError:  # pragma: no cover
    from adapter import PROTOCOL_FILLERS  # type: ignore
    from commitments import (PLACES, Commitment, CommitmentTracker, _norm, _sing, groundable, parse_objects,  # type: ignore
                             phrase_words, place_matches, refers_to, split_objects)

VERSION = "full-11m"  # full-2: acts that name no specific object are not listed (they can never be seen done)
# full-3 (roadmap Dec 3, section 2.1): instance ids kept; quantities; a search with a place needs the object there;
#   "unknown" is not labelled observed; only a correction or a newer plan/request replaces a plan (a guess does not);
#   a commitment once seen done stays done, and where the object is now is shown separately.
# full-4 (review 00): a target naming a furniture id needs that id; 'all' is not done while a matching object's place
#   is unknown; a search for N objects needs N found; plans/requests replace only plans of the same kind (a search plan
#   does not cancel a move plan); a timestamped memory of the robot's own sightings (kept when the map later says
#   'unknown'); negative evidence: a room the robot explored after a search request, without finding the object.
# full-5 (review 01): names match compounds and synonyms ('phone' ~ cellphone_0); all ids in a target must match; a
#   search for 'all' needs every match found; an older act arriving late never retracts a newer one; 'cup_1' and 'cup'
#   are the same object for replacement; completion needs a sighting that changed after the statement (a target that
#   already held is shown as such); remembered objects stay listed when the map drops them; "searched, not found" only
#   for the same room id and only if no match was seen there.
# full-6 (review 02): 'unknown in an unknown room' is unknown; a sighting's time is when its row last CHANGED; the map is
#   read at every message (observe_descr) so a row that existed before a plan cannot complete it; an older act arriving
#   after a newer one is retracted at once; oracle runs say "TRUE location (oracle)", not "OBSERVED by you"; each
#   ingested message is logged once ([p2f] ingest).
# full-7 (manual audit of the smoke test): a target is matched on its PLACE words only ("a different table in the living
#   room" -> table, living room); "different/another/new/other" targets need a matching place other than the one seen
#   when it was said; a target with no place words ("the rooms") counts as no stated place.
# full-8 (spot-check of the s4 smoke): a move is "done" only if the robot saw the object somewhere else (when it was
#   said, or held / elsewhere afterwards) and then at the target. First seen already at the target = "seen at the target,
#   never seen moved there" (it may have been there all along): not done, not pending; re-checked at every block.
RELATIVE = {"different", "another", "other", "new", "else"}
SYN = {"phone": {"cellphone", "smartphone"}, "cellphone": {"phone"}, "mug": {"cup"}, "cup": {"mug"}, "couch": {"sofa"},
       "sofa": {"couch"}, "tv": {"television"}, "television": {"tv"}, "car": {"vehicle"}, "vehicle": {"car"},
       "teddy": {"stuffed"}, "plush": {"stuffed"}, "laptop": {"computer"}, "computer": {"laptop"}}
_ID = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)*_\d+\b")
_COUNT = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "both": 2, "pair": 2}
_ALL = {"all", "every", "each"}
REPLACES = {"intention": {"intention", "request", "prediction"}, "request": {"intention", "request", "prediction"},
            "prediction": {"prediction"}, "report": {"report"}, "inference": {"inference"}}  # correction: everything
SAME_KIND = {"intention", "request", "prediction"}  # these replace an older act only if it has the same kind


def ids(phrase: str) -> set:
    """Simulator instance ids named in a phrase ('cushion_2'), lower case."""
    return set(_ID.findall(str(phrase).lower()))


def _word_ok(w: str, have: list) -> bool:
    return any(h == w or h in SYN.get(w, ()) or (len(w) >= 3 and h.endswith(w)) for h in have)


def name_matches(instance: str, phrase: str) -> bool:
    """refers_to, plus compounds ('phone' ~ cellphone_0, 'pot' ~ teapot_2) and a few synonyms ('mug' ~ cup_1)."""
    if refers_to(instance, phrase):
        return True
    have = [_sing(w) for w in _norm(instance).split() if not w.isdigit()]
    want = phrase_words(phrase)
    return bool(want and have) and (all(_word_ok(w, have) for w in want) or (len(want) == 1 and _word_ok(want[0], have[:1])))


def matches(instance: str, phrase: str) -> bool:
    """A phrase that names instance ids matches only those instances; otherwise by name."""
    named = ids(phrase)
    return instance.lower() in named if named else name_matches(instance, phrase)


def same_object(a: str, b: str) -> bool:
    """For replacement: the same ids; or one names ids and the other's words fit every id; or the same words."""
    ia, ib = ids(a), ids(b)
    if ia and ib:
        return ia == ib
    if ia or ib:
        named, other = (ia, b) if ia else (ib, a)
        return all(name_matches(i, other) for i in named)
    wa, wb = set(phrase_words(a)), set(phrase_words(b))
    return bool(wa) and wa == wb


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


def _spot(where: str) -> str:
    """full-10: the furniture (or holder) a map row names: its first id ('table_5 in kitchen_1' -> 'table_5'), else the
    whole row ('held by agent_1'). Two rows with the same spot are the same place, even if one lacks the room."""
    w = " ".join(str(where).strip().lower().split())
    m = _ID.match(w)
    return m.group(0) if m else w


def known(where: str) -> bool:
    w = str(where).strip().lower()
    return bool(w) and w.split()[0] not in ("unknown", "none")


def place_words(location: str) -> str:
    """Keep only words that can name a place: furniture/room vocabulary, ids, and words of the observed place itself."""
    _P = PLACES
    keep = [w for w in str(location).lower().replace(",", " ").replace("-", " ").split()  # full-11: 'dining-room'
            if _ID.fullmatch(w) or w.rstrip("s") in _P or w in _P or w.rstrip("s") in ("room", "area")]
    return " ".join(keep)


def has_place(location: str) -> bool:
    """A real place: an id, or a place word other than bare 'room(s)' / 'area(s)' ('the rooms' is no place)."""
    words = [w for w in phrase_words(_ID.sub(" ", place_words(location))) if w not in ("room", "area")]
    return bool(words) or bool(ids(location))


def place_ok(where: str, location: str) -> bool:
    """Like place_matches on the place words of the target; a target that names an id ('cabinet_2') needs that id."""
    location = place_words(location)
    if not has_place(location):
        return False
    named = ids(location)
    if not named:
        return place_matches(where, location)
    have = set(ids(where))
    rest = _ID.sub(" ", str(location).lower()).strip()
    return named <= have and (not phrase_words(rest) or place_matches(where, rest))
MODES = ("full", "advice", "evu", "state")  # state: diagnostic oracle (Stage 2), true locations only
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
    oracle: bool = False  # Stage 2: the object list given to summary() is the TRUE world graph (diagnostic only)

    def note_explored(self, room: str, step: int) -> None:
        """Negative evidence: the robot explored this room at this step (whatever it did not see there is not there,
        as far as it can tell)."""
        self.explored[str(room)] = int(step)

    def view(self, objs: dict) -> dict:
        """The current map, plus remembered objects the map no longer lists (shown as unknown now)."""
        v = dict(objs)
        for n in self.memory:
            v.setdefault(n, "unknown")
        return v

    def observe(self, objs: dict, step: int) -> None:
        """Keep a timestamped memory of the robot's own sightings; a later 'unknown' does not erase the last one."""
        for n, w in objs.items():
            m = self.memory.setdefault(n, {"where": "", "first": None, "last": None, "hist": []})
            if known(w) and w != m["where"]:  # a sighting is dated by when its map row last CHANGED
                m["where"], m["first"], m["last"] = w, step, step
                m.setdefault("hist", []).append((step, w))  # full-8: every change, to tell 'moved there' from 'was there'

    def observe_descr(self, objects_descr: str, step: int) -> None:
        """Read the robot's map at message time, so commitments know what was already true when they were made."""
        self.observe(parse_objects(objects_descr), int(step))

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
                    if e.source == source and e.status == "active" and key and same_object(e.object, obj) \
                            and (e.step, e.text) != (step, text) and e.step <= step \
                            and (act == "correction" or (e.act in REPLACES.get(act, ()) and
                                                         (act not in SAME_KIND or e.kind == kind))):
                        e.status = "retracted"
                c = Commitment(step, source, text, a["act_type"], obj, str(a.get("location", "none")),
                               kind=kind if kind in ("move", "search", "other") else "other",
                               before={n: m["where"] for n, m in self.memory.items() if m["where"] and matches(n, obj)})
                if any(e.source == source and e.status == "active" and e.step > step and same_object(e.object, obj) and
                       (e.act == "correction" or (act in REPLACES.get(e.act, ()) and
                                                  (e.act not in SAME_KIND or e.kind == c.kind))) for e in self.ledger):
                    c.status = "retracted"  # an older act that arrived late: the newer one already replaced it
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
            if self.mode in ("evu", "state") or text.strip().strip('"').lower().rstrip(".") in PROTOCOL_FILLERS:
                continue
            print(f"[p2f] ingest step={step} src={src} text={text[:60]!r}", flush=True)
            new = self.add(step, src, text, self.parse(src, text))
            print("[p2f] acts " + json.dumps([[c.act, c.kind, c.object, c.location, c.status] for c in new]), flush=True)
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
        placed = has_place(c.location)
        n = wanted(c.object)
        rel = bool(RELATIVE & set(str(c.location).lower().split()))
        if rel:  # "a different table": a matching place other than where it was when said
            seen_now = {nm: w for nm, w in objs.items() if matches(nm, c.object) and known(w)}
            ok = [nm for nm, w in seen_now.items() if place_ok(w, c.location) and c.before.get(nm) is not None
                  and _spot(c.before[nm]) != _spot(w)]
            return (len(ok) == len(match) and len(ok) >= 1) if n == "all" else len(ok) >= n
        if c.kind == "search":
            found = [w for w in seen if place_ok(w, c.location)] if placed else seen
            return (len(found) == len(match) and len(found) >= 1) if n == "all" else len(found) >= n
        if not placed:
            return False
        at = [w for w in seen if place_ok(w, c.location)]
        return (len(at) == len(match) and len(at) >= 1) if n == "all" else len(at) >= n

    def _moved(self, c: Commitment, n: str, w: str) -> bool:
        """full-9: n (now at w) was seen OFF the target (anything that does not satisfy c's place, held included) when c
        was said or afterwards. A second place that also satisfies the target (another table, for 'a table') is not a
        move. full-10: nor is a row naming the same spot as w (e.g. the same table with its room missing)."""
        def off(h):
            return not place_ok(h, c.location) and _spot(h) != _spot(w)
        b = c.before.get(n)
        hist = self.memory.get(n, {}).get("hist", [])
        return bool(b and known(b) and off(b)) or any(s >= c.step and off(h) for s, h in hist)

    def _mask_unmoved(self, c: Commitment, objs: dict) -> dict:
        """The map with every matching object that is at c's target but was never seen elsewhere since c was said
        (not where c.before had it, never held or elsewhere afterwards) turned to 'unknown'."""
        out = dict(objs)
        for n, w in objs.items():
            if not (matches(n, c.object) and known(w) and place_ok(w, c.location)):
                continue
            if not self._moved(c, n, w):
                out[n] = "unknown"
        return out

    def searched_not_found(self, c: Commitment) -> int | None:
        """Step at which the robot explored the searched room after the request without finding the object."""
        if c.kind != "search" or not has_place(c.location):
            return None
        if any(m["where"] and place_ok(m["where"], c.location) for n, m in self.memory.items() if matches(n, c.object)):
            return None  # something matching was seen there: not a negative result
        for room, s in self.explored.items():
            if s >= c.step and place_ok(room, c.location):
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
        objs = self.view(objs)
        if self.mode == "evu":
            return EVU
        if self.mode == "state":  # Stage 2 oracle ladder: the caller passes the TRUE object list; no messages, labels, advice
            rows = [(n, w) for n, w in sorted(objs.items()) if n not in self.memory or known(w)]
            if os.getenv("P2F_ORACLE_MASK") == "1":  # Stage 4 control (review 09): same rows and layout, locations hidden
                return "Where every object is right now (locations withheld, for diagnosis):\n" + \
                    "\n".join(f"- {n}: " + " ".join("withheld" for _ in w.split()) for n, w in rows) if objs else ""
            return "Where every object is right now (true state, for diagnosis):\n" + \
                "\n".join(f"- {n}: {w}" for n, w in rows) if objs else ""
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
                if self.oracle:
                    return f"- {n}: {w}, TRUE location (oracle)"
                return f"- {n}: {w}, OBSERVED by you" + (f" (seen at step {m['first']})" if m.get("first") is not None else "")
            if m.get("where"):
                return f"- {n}: last seen by you at {m['where']} (step {m['first']}); where it is now is unknown"
            return f"- {n}: location unknown (not observed)"
        lines += [mem(n, w) for n, w in sorted(shown.items())] or ["- none of the objects in the messages"]
        if self.mode == "advice":
            lines.append("Partner statements:")
            lines += [f"- step {s}: \"{t.strip()}\"" for s, _, t, _ in self.messages[-6:]] or ["- none"]
            return "\n".join(lines + [ADVICE_ONLY])
        active = named  # like the simulator, only specific objects are tracked; 'none', rooms and 'items' are not
        for c in active:  # once seen done, a commitment stays done (the object may move later: shown above),
            if c.seen_done and wanted(c.object) != "all":  # except 'all': a newly found match elsewhere reopens it
                continue
            c.already = c.unmoved = c.seen_done = False  # full-9: recomputed at every block (an object can leave and
            # come back); full-11: 'all' too ('done' must hold again with every match, newly found ones included)
            if not self.observed_done(c, objs):
                c.seen_done = False
                continue
            if c.kind == "move" and not (RELATIVE & set(str(c.location).lower().split())):
                if self.observed_done(c, self._mask_unmoved(c, objs)):
                    c.seen_done = True  # enough matching objects seen OFF the target first, and now on it
                else:
                    at = [n for n, w in objs.items() if matches(n, c.object) and known(w) and place_ok(w, c.location)]
                    if at and all(c.before.get(n) and (place_ok(c.before[n], c.location) or _spot(c.before[n]) == _spot(objs[n]))
                                  for n in at):
                        c.already = True  # every one was already there when it was said; none seen to leave
                    else:
                        c.unmoved = True  # at the target, but not (all) seen moved there since it was said
            else:  # full-10: judged on the objects that were already there when it was said (same spot) alone, so an
                # unrelated new sighting elsewhere does not turn 'already true' into 'done'
                old = {n: (w if c.before.get(n) and _spot(c.before[n]) == _spot(w) else "unknown")
                       for n, w in objs.items() if matches(n, c.object)}
                if c.before and self.observed_done(c, {**objs, **old}):
                    c.already = True  # the target already held when it was said
                else:
                    c.seen_done = True
        done = {id(c): c.seen_done for c in active}

        searched = {id(c): self.searched_not_found(c) for c in active if not done[id(c)]}
        searched = {k: v for k, v in searched.items() if v is not None}

        def pick(*acts):
            return [c for c in active if c.act in acts and not done[id(c)] and id(c) not in searched and not c.already]
            # full-11: 'seen at the target, never seen moved there' stays pending too: nobody is seen to have done it
        seen_done = [c for c in active if done[id(c)]]
        if seen_done:
            lines.append("Already done (you saw it): " + "; ".join(self._what(c) for c in seen_done))
        al = [c for c in active if c.already and not c.seen_done]
        if al:
            lines.append("Already true when it was said (not evidence that anyone acted): " + "; ".join(self._what(c) for c in al))
        um = [c for c in active if c.unmoved and not c.seen_done and not c.already]
        if um:
            lines.append("Seen at the target, but never seen moved there (it may have been there all along; not evidence "
                         "that anyone acted): " + "; ".join(self._what(c) for c in um))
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
