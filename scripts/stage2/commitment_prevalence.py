"""How often does PARTNR-Dialog give our method something to fix? (Dec 8 plan, experiment 2; first, automatic pass.)

    PYTHONPATH=<repo>/src python3 commitment_prevalence.py <pilot dir>/<model> <arms, comma-separated>

For every episode run: the partner's PLANS about named objects ("I'll move the X"), whether the partner actually moved
that object afterwards (a successful Place by the speaker), and whether the LISTENER stopped (declared Done) while a
partner plan was still not carried out. Plans come from the tracker's parse ('[p2f] acts', arms with a tracker) or,
in arms without one (raw), from the speaker's own sentences with 'I will / I'll / I'm going to' that name an object of
the episode (a keyword heuristic, marked as such). Automatic and approximate: who moved an object, and whether the
listener's stop mattered, still need a human check. No episode content is printed beyond counts.
"""
import ast
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from episode_log import ANSI, episodes, facts  # noqa: E402
from p2f.partnr.full_belief import ids, name_matches  # noqa: E402  (tracker phrases vs instances)

UID = {"task giver": "1", "task receiver": "0"}
ACT = re.compile(r"Now Executing: \{(\d+): \('(Place|Pick)', '([^']*)'")
PLAN = re.compile(r"\b(i'll|i will|i am going to|i'm going to|let me)\b", re.I)
TRANSFER = re.compile(r"\b(?:put|place|move|take|bring|set|carry|transfer)\s+(.+?)\s+"
                      r"(into|inside|within|onto|on|in|to|at)\s+(.+)", re.I)
DESTINATION = {"on": "on", "onto": "on", "in": "within", "into": "within",
               "inside": "within", "within": "within"}


def objects_of(lines):
    return sorted({m[1] for l in lines for m in re.finditer(r"\b([a-z][a-z_]*_\d+):", l)})


def tracked_plans(lines):
    for i, line in enumerate(lines):
        m = re.match(r"\[p2f\] ingest step=\d+ src=(task giver|task receiver) text=", line)
        if m and i + 2 < len(lines):
            acts = next((row[len("[p2f] acts "):] for row in lines[i + 1:i + 4]
                         if row.startswith("[p2f] acts ")), "[]")
            for act, kind, obj, loc, _ in json.loads(acts):
                if act in ("intention", "prediction") and kind == "move" and obj not in ("none", ""):
                    yield UID[m[1]], obj, loc, i


def resolve_instance(phrase, instances):
    named = ids(phrase)
    if named:
        return next(iter(named)) if len(named) == 1 and named <= instances else None
    matches = [name for name in instances if name_matches(name, phrase)]
    return matches[0] if len(matches) == 1 else None


def spoken_plans(lines):
    for i, line in enumerate(lines):
        m = re.match(r"\[p2f\] speech sent from=agent_(\d+) sha=\w+ text=(.*)$", line)
        if not m:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", ast.literal_eval(m[2])):
            intent = PLAN.search(sentence)
            transfer = TRANSFER.search(sentence, intent.end()) if intent else None
            if transfer:
                obj, prep, target = transfer.groups()
                yield m[1], obj, f"{prep} {target}", i


def instance_plans(lines, tracker, objects, targets):
    """Extract unambiguous object and destination instances for the audited probe."""
    for uid, obj, loc, line in (tracked_plans(lines) if tracker else spoken_plans(lines)):
        prep, _, rest = loc.strip().lower().partition(" ")
        relation = DESTINATION.get(prep)
        target_phrase = rest if prep in (*DESTINATION, "at", "to") else loc
        instance = resolve_instance(obj, objects)
        target = resolve_instance(target_phrase, targets)
        if instance and target:
            yield int(uid), instance, target, relation, line


def plans(lines, tracker: bool, objects=None):
    """[(speaker uid, object phrase, line index)] of partner plans to move a named object."""
    out = []
    if tracker:
        return [(uid, obj, i) for uid, obj, _, i in tracked_plans(lines)]
    else:
        objs = objects_of(lines) if objects is None else objects
        for i, l in enumerate(lines):
            m = re.match(r"\[p2f\] speech sent from=agent_(\d+) sha=\w+ text=(.*)$", l)
            if not m:
                continue
            text = ast.literal_eval(m[2])
            for sent in re.split(r"(?<=[.!?])\s+", text):
                if PLAN.search(sent):
                    words = set(re.findall(r"[a-z]+", sent.lower()))
                    for o in objs:
                        w = [x for x in o.split("_")[:-1] if x]
                        tail = w[-2:] if len(w) >= 2 else w  # 'toy_construction_set_0' -> 'construction set'
                        if w and all(x in words or x.rstrip("s") in words or x + "s" in words for x in tail):
                            out.append((m[1], o, i))
    return out


def main() -> None:
    root, arms = Path(sys.argv[1]), sys.argv[2].split(",")
    for arm in arms:
        c = collections.Counter()
        for f in sorted((root / arm).glob("*/run.log")):
            for e in episodes(ANSI.sub("", f.read_text(errors="replace"))):
                lines, ok = e["lines"], facts(e).get("task_state_success") == 1.0
                tracker = any(l.startswith("[p2f] acts ") for l in lines)
                ps = plans(lines, tracker)
                placed = []  # (uid, object instance, line index) of successful Places
                for i, l in enumerate(lines):
                    m = ACT.search(l)
                    if m and m[2] == "Place":
                        res = next((x for x in lines[i + 1:i + 60] if x.startswith("Result:") or "Now Executing" in x), "")
                        if "Successful" in res:
                            placed.append((m[1], m[3].split(",")[0].strip(), i))
                stops = {m[1]: i for i, l in enumerate(lines) if (m := re.match(r"\[p2f\] stop uid=(\d) step=\d+ done=True", l))}
                seen = set()
                c["runs"] += 1
                c["runs_failed"] += not ok
                open_at_stop = False
                for uid, obj, i in ps:
                    key = (uid, obj.lower())
                    if key in seen:
                        continue
                    seen.add(key)
                    c["plans"] += 1
                    done_by_speaker = [j for u, o, j in placed if u == uid and j > i and name_matches(o, obj.lower())]
                    done_by_anyone = [j for u, o, j in placed if j > i and name_matches(o, obj.lower())]
                    c["plans_kept"] += bool(done_by_speaker)
                    c["plans_done_by_listener"] += bool(done_by_anyone) and not done_by_speaker
                    c["plans_never_done"] += not done_by_anyone
                    listener = "0" if uid == "1" else "1"
                    if listener in stops and stops[listener] > i and not any(j < stops[listener] for j in done_by_anyone):
                        c["listener_done_while_plan_open"] += 1
                        open_at_stop = True
                c["runs_listener_done_while_plan_open"] += open_at_stop
                c["of_those_failed"] += open_at_stop and not ok
        src = "tracker parse" if arm.split("_")[0].rstrip("0123456789") in ("full", "advice") else "keyword heuristic"
        print(f"{arm} ({src}): " + json.dumps(dict(c)))


if __name__ == "__main__":
    main()
