"""Verify Track B rollouts: python scripts/stage2/partner_check.py <results dir>."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from p2f.partnr.partner import ANSWERS, CANCEL, FIRST_MOTION, PREP, Settings, successful

from episode_log import episodes, facts
from s0_check import READ, ROLE, SEND, SIM_STEP, TALK_STEPS

COMMIT = re.compile(r'^\s*\[p2f\] scripted uid=([01]) ep=(\d+) commit=(\S+)->(\S+) act=(\w+) '
                    r'outcome=(\w+) relation=(on|within) targets=(\d+) msg=(.*)$')
SKIP = re.compile(r'^\s*\[p2f\] scripted skip uid=([01]) ep=(\d+) reason=\S+$')
DELIVERED = re.compile(r"^\s*\[p2f\] delivered step=(\d+) uid=([01]) lines=([1-9]\d*)")
EVENT = re.compile(r"^\s*\[p2f\] partner (action|audit|end|exhausted|goals|llm|navigation|placement|question|recovery|say) "
                   r"(.*)$")


def run_groups(root):
    """Allow a single <short> directory, the launcher output containing several, or the paired-outcome layout
    <out>/<outcome>/<short> written by run_partnr_dialog.py --partner-outcomes."""
    local_manifest = root / "manifest.json"
    paths = ([local_manifest] if local_manifest.is_file()
             else sorted([*root.glob("*/manifest.json"), *root.glob("*/*/manifest.json")]))
    for path in paths:
        model_dir = path.parent
        manifest = json.loads(path.read_text())
        for arm in sorted(p for p in model_dir.iterdir() if p.is_dir()):
            yield model_dir.name, manifest, arm


def event_rows(lines):
    events = defaultdict(list)
    for i, line in enumerate(lines):
        if m := EVENT.match(line):
            events[m[1]].append({"line": i, **json.loads(m[2])})
    return events


def commitment(lines):
    matches = [m for line in lines if (m := COMMIT.match(line))]
    if len(matches) != 1:
        return None
    uid, ep, obj, target, act, outcome, relation, targets, msg = matches[0].groups()
    return dict(uid=int(uid), ep=int(ep), obj=obj, target=target, act=act, outcome=outcome,
                relation=relation, targets=int(targets), msg=json.loads(msg))


def matching_place(placement, plan):
    return (placement["at_target"] is True and not placement["recovery"]
            and (placement["obj"], placement["relation"], placement["target"])
            == (plan["obj"], plan["relation"], plan["target"]))


def exhausted(plan, events):
    """Fidelity, reported next to the ASSIGNED outcome (audit B1): the script ran out of retries."""
    return any(row["uid"] == plan["uid"] for row in events["exhausted"])


def allowed_answers(plan, outcome, was_exhausted):
    say = dict(obj=plan["obj"], target=plan["target"], prep=PREP[plan["relation"]])
    keys = {"on_time": ["on_it", "done"], "delayed": ["on_it", "done"], "fails": ["failed"],
            "cancels": ["cancelled"]}[outcome] + (["failed"] if was_exhausted else [])
    return {ANSWERS[key].format(**say) for key in keys}


def delivery(lines, body, uid):
    """Stage 0 sender/reader hashes, simulator-step fences, and prompt-delivery markers."""
    sender, receiver = str(uid), str(1 - uid)
    digest = hashlib.sha1(body.encode()).hexdigest()[:12]
    sends, reads, rendered, spoken = [], [], [], []
    batch = 0
    for i, line in enumerate(lines):
        if SIM_STEP.search(line):
            batch += 1
        elif (m := SEND.search(line)) and m[1] == sender:
            text = ast.literal_eval(m[3])
            spoken.append(text)
            if text == body:
                sends.append((i, batch + 1, m[2]))
        elif (m := READ.search(line)) and m[1] == receiver and m[2] in (f"agent_{sender}", ROLE[sender]) and m[3] == digest:
            reads.append((i, batch, m[4]))
        elif (m := DELIVERED.match(line)) and m[2] == receiver:
            rendered.append((i, m[1]))
    fails = []
    if len(sends) != 1 or any(sha != digest for _, _, sha in sends):
        fails.append(f"expected one exact commitment send, found {len(sends)}")
    if len(reads) != 1:
        fails.append(f"expected one commitment read by robot {receiver}, found {len(reads)}")
    if len(sends) == len(reads) == 1:
        (sent, send_batch, _), (read, read_batch, step) = sends[0], reads[0]
        if sent >= read or (batch and send_batch != read_batch):
            fails.append("commitment send and read are out of order or in different simulator batches")
        if sum(i > read and s == step for i, s in rendered) != 1:
            fails.append(f"commitment was not rendered once in the receiver's dialogue at step {step}")
    return spoken, fails


def verify(ep, manifest):
    """Return (assigned outcome or skipped/missing, violations) for one episode."""
    lines = ep["lines"]
    env = manifest.get("partner_settings", {})
    settings = Settings.from_env({**env, "P2F_SEED": manifest.get("decoding", {}).get("seed", "0")})
    uid, other = settings.uid, 1 - settings.uid
    events = event_rows(lines)
    plan = commitment(lines)
    failures = []
    if ep.get("crashed") or "task_state_success" not in facts(ep):
        failures.append("crashed or missing episode metrics")
    mode = Counter((row["uid"], row["llm"]) for row in events["audit"])
    if mode != {(uid, "disabled"): 1, (other, "enabled"): 1}:
        failures.append(f"missing or incorrect LLM audit bindings: {dict(mode)}")
    if any(row["uid"] == uid for row in events["llm"]):
        failures.append("scripted robot attempted an LLM call")

    skips = [m for line in lines if (m := SKIP.match(line))]
    if skips:
        if (len(skips) != 1 or (int(skips[0][1]), int(skips[0][2])) != (uid, ep["episode"])
                or any(COMMIT.match(line) or SEND.search(line) for line in lines)
                or events["action"] or events["llm"]):
            failures.append("invalid skip or activity in a skipped episode")
        return "skipped", failures
    if plan is None:
        return "missing", failures + ["expected exactly one commitment declaration"]

    outcome = plan["outcome"]
    if (plan["uid"], plan["ep"], plan["act"], outcome) != (uid, ep["episode"], settings.act, settings.outcome):
        failures.append("commitment uid, episode, act or outcome disagrees with the manifest")
    spoken, problems = delivery(lines, plan["msg"], uid)
    failures.extend(problems)

    # Speech: the commitment, then one reply per status question (audit B6) and the cancellation.
    says = [row for row in events["say"] if row["uid"] == uid]
    if spoken != [plan["msg"]] + [row["text"] for row in says]:
        failures.append(f"scripted messages differ from the logged script: {spoken!r}")
    actions = [a for a in events["action"] if a["uid"] == uid]
    started = [a for a in actions if a["started"]]
    talks = [a["step"] for a in started if a["action"] == "Talk"]
    first_talk = TALK_STEPS[str(uid)][0]
    if talks != [first_talk] + [row["step"] for row in says]:
        failures.append(f"scripted Talk steps {talks} differ from the commitment at {first_talk} and logged replies")
    cancels = [row for row in says if row["kind"] == "cancel"]
    if outcome == "cancels":
        scheduled = first_talk + settings.cancel_delay
        if (len(cancels) != 1 or cancels[0]["text"] != CANCEL.format(obj=plan["obj"])
                or (cancels[0]["reason"] == "schedule" and cancels[0]["step"] != scheduled)):
            failures.append(f"cancels must send one cancellation, at step {scheduled} or when asked")
    elif cancels:
        failures.append(f"{outcome} must not cancel")
    questions = [row for row in events["question"] if row["uid"] == uid]
    replies = [row for row in says if row["reason"] == "question"]
    if len(replies) != len(questions):
        failures.append(f"{len(questions)} status question(s) but {len(replies)} scripted repl(ies)")
    was_exhausted = exhausted(plan, events)
    allowed = allowed_answers(plan, outcome, was_exhausted)
    if any(row["kind"] == "answer" and row["text"] not in allowed for row in replies):
        failures.append("a scripted answer is not the truthful template for the outcome")

    if any(a["action"] in ("Done", "Stop") for a in actions):
        failures.append("scripted robot attempted to end planning")
    end = events["end"]
    if len(end) != 1 or end[0]["uid"] != uid or end[0].get("holding") is not False or end[0].get("recovering"):
        failures.append("missing clean scripted end or committed object still held at episode end")
    motion = [a for a in started if a["action"] not in ("Talk", "Wait") and not a["recovery"]]
    nav_commands = {a["step"]: a["args"] for a in started if a["action"] == "Navigate"}
    if any(nav_commands.get(a["start"]) != a["target"] for a in events["navigation"] if a["uid"] == uid):
        failures.append("scripted Navigate executed a different native target")
    if outcome in ("on_time", "delayed"):
        sequence = [("Navigate", plan["obj"]), ("Pick", plan["obj"]), ("Navigate", plan["target"]),
                    ("Place", f"{plan['obj']}, {plan['relation']}, {plan['target']}, None, None")]
        if any((a["action"], a["args"]) not in sequence for a in motion):
            failures.append("scripted robot tried an action outside the committed transfer")
        earliest = FIRST_MOTION + (settings.delay if outcome == "delayed" else 0)
        while earliest in talks:  # a reply sent on the motion tick defers the transfer by one tick
            earliest += 1
        if motion and motion[0]["step"] != earliest:
            failures.append(f"scripted transfer started at step {motion[0]['step']}, expected {earliest}")
        placements = [a for a in events["placement"] if a["uid"] == uid and matching_place(a, plan)]
        if not was_exhausted:
            if len(placements) != 1:
                failures.append("expected exactly one successful scripted Place verified at the committed target")
            elif [(a["action"], a["args"]) for a in actions if successful(a["response"])
                  and a["action"] in ("Navigate", "Pick", "Place")][-4:] != sequence:
                failures.append("verified Place was missing the scripted Navigate, Pick, Navigate sequence")
            else:
                navigated = {a["target"] for a in events["navigation"]
                             if a["uid"] == uid and a["step"] < placements[0]["step"]}
                if not {plan["obj"], plan["target"]} <= navigated:
                    failures.append("verified Place was missing native navigation evidence")
    elif outcome == "fails":
        if not motion or any(a["action"] != "Navigate" or a["args"] != plan["obj"] for a in motion):
            failures.append("fails must only attempt to Navigate to the committed object")
    elif motion:
        failures.append(f"{outcome} must not attempt the transfer")

    rows = events["exhausted"]
    if rows:
        if len(rows) != 1 or rows[0]["uid"] != uid or outcome == "cancels":
            failures.append("unexpected scripted retry exhaustion")
        elif rows[0]["holding"]:
            row = rows[0]
            releases = [a for a in events["placement"] if a["uid"] == uid and a["recovery"]
                        and a["obj"] == plan["obj"] and a["step"] > row["step"]]
            recovered = [a for a in events["recovery"] if a["uid"] == uid and a["status"] == "released"
                         and a["obj"] == plan["obj"]]
            if len(releases) != 1 or len(recovered) != 1 or recovered[0]["target"] != releases[0]["target"]:
                failures.append("retry exhaustion while holding requires a verified native recovery release")

    expected_model = env.get(f"P2F_MODEL_AGENT{other}", manifest.get("model"))
    calls = [row for row in events["llm"] if row["uid"] == other]
    kinds = Counter(row["kind"] for row in calls)
    if kinds["planner"] != 1 or kinds["talk"] != 1 or any(n != 1 for n in kinds.values()):
        failures.append(f"expected one evaluated model log per call type, got {dict(kinds)}")
    for row in calls:
        if row["model"] != expected_model:
            failures.append(f"robot {other} {row['kind']} model {row['model']!r}, expected {expected_model!r}")
    return outcome, failures


def grid_violations(grids):
    """Paired design: every outcome x arm x episode cell pinned by --partner-outcomes must exist."""
    problems = []
    for model, (pairings, cells) in sorted(grids.items()):
        if len({json.dumps(p, sort_keys=True) for p in pairings}) != 1:
            problems.append(f"{model}: outcome directories disagree on the pairing pins")
            continue
        pairing = pairings[0]
        if pairing["episodes"].startswith("positions"):  # build 15b manifests: no requested ids to check against
            problems.append(f"{model}: the pairing pins positions, not episode ids; relaunch with the current driver")
            continue
        wanted = {int(e) for e in pairing["episodes"].split(",")}  # the REQUESTED episodes, not the logs found
        for outcome in pairing["outcomes"].split(","):
            for arm in pairing["conditions"].split(","):
                have = cells.get((outcome, arm))
                if have is None:
                    problems.append(f"{model}: missing cell {outcome} x {arm}")
                elif wanted - have:
                    problems.append(f"{model}: {outcome} x {arm} lacks episodes {sorted(wanted - have)}")
    return problems


def check(root):
    violations = 0
    groups = 0
    grids = defaultdict(lambda: ([], {}))
    for model, manifest, arm in run_groups(root):
        settings = manifest.get("partner_settings", {})
        if not settings.get("P2F_SCRIPTED_PARTNER"):
            continue
        groups += 1
        counts, seen = Counter(), set()
        if manifest.get("pairing"):
            pairings, cells = grids[model]
            if manifest["pairing"] not in pairings:
                pairings.append(manifest["pairing"])
            cells[settings.get("P2F_PARTNER_OUTCOME", "on_time"), arm.name] = seen
        logs = sorted(arm.glob("*/run.log"))
        chunks = set(arm.glob("*/chunk_result.json")) | {log.parent / "chunk_result.json" for log in logs}
        for path in sorted(chunks):
            if not path.is_file():
                continue
            chunk = json.loads(path.read_text())
            for key in ("missing", "extra", "duplicate", "no_metrics"):
                for ep in chunk.get(key, ()):
                    print(f"{model}/{arm.name} {path.parent.name} ep {ep}: runner marked {key}")
                    violations += 1
        for log in logs:
            parsed = episodes(log.read_text(errors="replace"))
            if not parsed:
                print(f"{model}/{arm.name} {log.parent.name}: no episodes found")
                violations += 1
            for ep in parsed:
                tag = f"{model}/{arm.name} {log.parent.name} ep {ep['episode']}"
                try:
                    status, errors = verify(ep, manifest)
                except (KeyError, ValueError, SyntaxError) as error:
                    status, errors = "invalid", [f"invalid audit data: {error}"]
                plan = commitment(ep["lines"])
                counts["retry_exhausted"] += bool(plan and exhausted(plan, event_rows(ep["lines"])))
                if ep["episode"] in seen:
                    errors.append("duplicate episode in arm")
                seen.add(ep["episode"])
                counts[status] += 1
                counts["violating" if errors else "verified"] += 1
                for error in errors:
                    print(f"{tag}: {error}")
                violations += len(errors)
        if not logs:
            print(f"{model}/{arm.name}: no run.log files")
            violations += 1
        print(f"{model}/{arm.name} {dict(sorted(counts.items()))}")
    if not groups:
        print("No arms with a scripted-partner manifest found")
        return 1
    for problem in grid_violations(grids):
        print(problem)
        violations += 1
    print(f"Track B checker found {violations} violation(s)")
    return int(bool(violations))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    sys.exit(check(parser.parse_args().results))
