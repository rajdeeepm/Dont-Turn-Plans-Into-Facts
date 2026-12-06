"""Check Stage 0 delivery: s0_check.py <model dir> <arms,CSV> <episodes,CSV>."""
import ast
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import re
import sys
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from episode_log import episodes, facts  # noqa: E402

FILLER = {"i am listening", "i'm listening"}
ROLE = {"0": "task receiver", "1": "task giver"}


def talks(trace: str, include_fillers: bool = False) -> list:
    """(step, text) of this agent's own non-filler Talk[...] actions."""
    out = []
    for m in re.finditer(r"Talk\[((?:(?!Assigned!|\nTalk\[).)*?)\]\s*\nAssigned!Result: Success, your message has been delivered!"
                         r"(?:(?!Talk\[).)*?Current step is (\d+)",  # one Talk, its own result (review 04)
                         trace, re.S):  # only messages the simulator confirms as sent (not an unparsed Talk)
        raw = m[1].strip().strip('"')  # raw text: blank lines inside a message matter for same()
        if include_fillers or " ".join(raw.split()).lower().rstrip(".") not in FILLER:  # an EMPTY message (answer dropped) is still sent
            out.append((int(m[2]), raw))
    return out


def norm(s: str) -> str:
    return " ".join(re.sub(r'[\"\\]', " ", s).split()).lower()


def entries(text: str) -> list:
    """(step, role, normalized body) of every dialogue line 'Step k, <role>:"..."' in a prompt or trace."""
    return [(int(m[1]), m[2], norm(m[3])) for m in
            re.finditer(r"Step (\d+), (task giver|task receiver):(.*?)(?=\n\n|\nCurrent step|\nStep \d+, task|\Z)", text, re.S)]


def count_msg(ents: list, step: int, role: str, body: str) -> int:
    """How many dialogue lines carry THIS message: same step, same sender role, same text."""
    return sum(1 for s, r, b in ents if s == step and r == role and same(b, body))


def same(received: str, sent: str) -> bool:
    """The received dialogue line carries this sent text. Dialogue lines are split at blank lines, so a message that
    itself contains a blank line is read up to it: then the received text must be a prefix (40+ chars) of the sent one."""
    t = norm(sent)
    return received == t or ("\n\n" in sent and len(received) >= 40 and t.startswith(received))


SEND = re.compile(r"\[p2f\] speech sent from=agent_([01]) sha=(\w+) text=(.*)$")
READ = re.compile(r"\[p2f\] speech read uid=([01]) from=(agent_[01]|task giver|task receiver) sha=(\w+) step=(\d+)")
PLAN = re.compile(r"\[p2f\] (?:(?:delivered|full block|talk block) step=(\d+) uid=([01])"
                  r"|stop uid=([01]) step=(\d+)|talk turn skipped .*? step=(\d+) uid=([01]))"
                  r"|Now Executing: \{([01]):")
INGEST = re.compile(r"\[p2f\] ingest step=(\d+) src=(.*?) text=(.*)$")
SIM_STEP = re.compile(r"\bSim Step (?:\d+(?:\.\d+)?|unknown)\s*$")
TALK_STEPS = {"0": (2, 4, 6), "1": (1, 3, 5)}


@dataclass(frozen=True)
class Prompt:
    saved: int
    built: int
    name: str
    text: str
    dated: bool = True


class Send(NamedTuple):
    line: int
    batch: int
    uid: str
    sha: str
    body: str


class Read(NamedTuple):
    line: int
    batch: int
    uid: str
    role: str
    sha: str
    step: int


def saved_prompts(res: Path, uid: str, ep: str) -> list[Prompt]:
    """Read numbered snapshots and the final copies of each prompt."""
    root = res / "prompts" / uid
    name = f"episode_{ep}_0"
    prompts = []
    for kind in ("prompts", "prompts_message"):
        copies = []
        for path in (root / name).glob(f"*-{kind}-{uid}.txt"):
            saved = int(path.name.split("-")[0])
            built = (saved if saved > 6 else 0) if kind == "prompts" else max(
                (step for step in TALK_STEPS[uid] if step <= saved), default=0)
            with path.open(errors="replace", newline="") as f:
                copies.append(Prompt(saved, built, path.name, f.read()))
        prompts.extend(sorted(copies, key=lambda p: p.saved))
        path = root / f"{kind}-{name}-{uid}.txt"
        if path.is_file():
            latest = max(copies, key=lambda p: p.saved, default=None)
            with path.open(errors="replace", newline="") as f:
                body = f.read()
            prompts.append(Prompt(latest.saved if latest else 0, latest.built if latest else 0,
                                  path.name, body, dated=bool(latest and latest.text == body)))
    return prompts


def _check_dialogue(text, name, pattern, expected, forbidden, fails, optional=None):
    actual = Counter((int(m[1]), m[2], m[3]) for m in pattern.finditer(text))
    # An undated final copy may come from an empty answer that skipped numbered saving.
    for row, limit in (optional or {}).items():
        if 0 < actual[row] <= limit:
            del actual[row]
    for row, count in expected.items():
        if actual[row] != count:
            step, role, body = row
            fails.append(f"{name} x{actual[row]}, expected {count} at step {step}, {role}: {body[:80]!r}")
    for step, role, body in actual.keys() - expected.keys():
        reason = "post-stop speech" if (step, role, body) in forbidden else "unexpected dialogue line"
        fails.append(f"{name}: {reason} at step {step}, {role}: {body[:80]!r}")


def exact(lines: list, tr: dict, tp: dict, base: str, tag: str) -> list:
    """Pair ordered batches and check receiver traces, saved prompts and ingests."""
    sent, reads, plans, stop, ingests = [], [], defaultdict(list), {}, []
    delivered = set()
    fails, unchecked = [], set()
    batch = 0
    for i, line in enumerate(lines):
        if SIM_STEP.search(line):
            batch += 1  # a send is printed before this fence, its reads after
        elif m := SEND.search(line):
            sent.append(Send(i, batch + 1, m[1], m[2], ast.literal_eval(m[3])))
        elif m := READ.search(line):
            role = ROLE[m[2][-1]] if m[2].startswith("agent_") else m[2]
            reads.append(Read(i, batch, m[1], role, m[3], int(m[4])))
            if (m[1], int(m[4])) in delivered and m[1] not in stop:
                fails.append(f"{tag} uid {m[1]} step {m[4]}: speech read after delivery at the same step")
        elif m := INGEST.search(line):
            ingests.append((i, int(m[1]), m[2], ast.literal_eval(m[3])))
        elif m := PLAN.search(line):
            uid = m[2] or m[3] or m[6] or m[7]
            step = m[1] or m[4] or m[5]
            plans[uid].append((i, batch, int(step) if step else None))
            if "[p2f] delivered " in line:
                delivered.add((uid, int(step)))
            if m[3]:
                stop.setdefault(uid, i)
    if not sent and not reads:
        unchecked.add("no speech send or read markers in this episode")
    if not batch and (sent or reads):
        unchecked.add("simulator batch boundaries are unavailable; pairing uses the sender trace and receiver plan order")

    def next_plan(uid, i):
        return next((p for p in plans[uid] if p[0] > i and p[0] <= stop.get(uid, len(lines))), None)

    expected_ingests = []
    stopped_missing = late_reads = 0
    for uid, sender in (("0", "1"), ("1", "0")):
        role = ROLE[sender]
        sends = [s for s in sent if s.uid == sender]
        received = [r for r in reads if r.uid == uid]
        send_batches, read_batches = defaultdict(list), defaultdict(list)
        trace_sends = talks(tr[sender], include_fillers=True)
        trace_steps = {}
        if len(trace_sends) == len(sends) and all(norm(t) == norm(s.body) for (_, t), s in zip(trace_sends, sends)):
            trace_steps = {s.line: step + 1 for (step, _), s in zip(trace_sends, sends)}
        for send in sends:
            plan = next_plan(uid, send.line)
            key = send.batch if batch else trace_steps.get(send.line, plan[2] if plan else None)
            send_batches[key].append(send)
        for read in received:
            read_batches[read.batch if batch else read.step].append(read)
        # With no step evidence, an ordered read before the next send can still be checked for payload.
        if None in send_batches:
            for send in send_batches.pop(None):
                end = next((s.line for s in sends if s.line > send.line), len(lines))
                read = next((r for r in received if send.line < r.line < end), None)
                send_batches[read.step if read else None].append(send)

        active, forbidden = [], set()
        for key in send_batches.keys() | read_batches.keys():
            batch_sends, batch_reads = send_batches[key], read_batches[key]
            steps = {trace_steps[s.line] for s in batch_sends if s.line in trace_steps}
            if batch:
                steps.update(r.step for r in reads if r.batch == key)
                for read in batch_reads:
                    plan = next_plan(uid, read.line)
                    if plan and plan[1] == key and plan[2] is not None:
                        steps.add(plan[2])
            if len(steps) > 1:
                fails.append(f"{tag} uid {uid}: conflicting steps in speech batch {key}: {sorted(steps)}")
            for offset, send in enumerate(batch_sends):
                body = send.body
                if offset >= len(batch_reads):
                    step = trace_steps.get(send.line)
                    later_prompt = step is not None and any(p.built >= step for p in tp[uid])
                    if next_plan(uid, send.line) or (later_prompt and uid not in stop):
                        fails.append(f"{tag} {sender}->{uid}: sent but never read: {body[:80]!r}")
                    elif uid in stop:
                        stopped_missing += 1
                    else:
                        unchecked.add(f"uid {uid} has a missing read with no later plan or stop: {body[:80]!r}")
                    continue
                read = batch_reads[offset]
                if send.line >= read.line or (read.role, read.sha) != (role, send.sha):
                    fails.append(f"{tag} uid {uid} step {read.step}: read with no matching send in order: {body[:80]!r}")
                    continue
                row = (read.step, role, body)
                if read.line > stop.get(uid, len(lines)):
                    late_reads += 1
                    forbidden.add(row)
                else:
                    active.append(row)
                    if base in ("full", "advice") and body.strip().strip('"').lower().rstrip(".") not in FILLER:
                        expected_ingests.append((read.line, *row))
            for _, _, _, _, sha, step in batch_reads[len(batch_sends):]:
                fails.append(f"{tag} uid {uid} step {step}: read with no matching send (duplicate or stale): sha {sha}")

        bodies = {s.body for s in sends}
        if not bodies:
            continue
        alternatives = "|".join(re.escape(t) for t in sorted(bodies, key=lambda t: (-len(t), t)))
        pattern = re.compile(r'^Step (\d+), (task giver|task receiver):""(' + alternatives + r')""$', re.M)
        name = f"{tag} uid {uid}"
        _check_dialogue(tr[uid], name + " action trace", pattern, Counter(active), forbidden, fails)
        if active:
            last_read = max(s for s, _, _ in active)
            if not any(p.dated and p.built >= last_read for p in tp[uid]):
                unchecked.add(f"uid {uid} has no dated request built at or after its last read")
        for p in tp[uid]:
            want = Counter(row for row in active if row[0] <= p.built)
            optional = None
            if not p.dated and p.text:
                unchecked.add(f"uid {uid} {p.name} has no matching numbered copy to date it")
                optional = Counter(active) - want
            _check_dialogue(p.text, f"{name} {p.name}", pattern, want, forbidden, fails, optional)

    prefix_checks = 0
    if len(ingests) != len(expected_ingests):
        fails.append(f"{tag}: tracker ingested {len(ingests)} messages, expected {len(expected_ingests)}")
    for (i, step, role, body), (j, got_step, got_role, got) in zip(sorted(expected_ingests), ingests):
        prefix = len(body) > 60 and len(got) == 60
        prefix_checks += prefix
        if j <= i or (got_step, got_role, got) != (step, role, body[:60] if prefix else body):
            fails.append(f"{tag} step {step} {role}: tracker ingested {got!r}, expected {body[:80]!r}")
    if prefix_checks:
        unchecked.add(f"tracker text after character 60 for {prefix_checks} ingests (only 60 chars are compared)")
    print(f"  {tag}: exact check, {len(sent)} sent, {len(reads)} read, "
          f"{stopped_missing} missing reads and {late_reads} reads by stopped robots")
    for info in sorted(unchecked):
        print(f"  {tag}: UNCHECKED {info}")
    return fails


def main() -> None:
    root, conds, want = Path(sys.argv[1]), sys.argv[2].split(","), sys.argv[3].split(",")
    fails = []
    for cond in conds:
        base = cond.split("_")[0].rstrip("0123456789")
        logs = sorted((root / cond).glob("*/run.log"))
        if not logs:
            fails.append(f"{cond}: no run.log")
            continue
        eps = defaultdict(list)
        imported = set()
        for log in logs:
            text = log.read_text(errors="replace")
            imported.update(re.findall(r"\[p2f\] full_belief (\S+) mode=\S+ file=(\S+)", text))
            for ep in episodes(text):
                eps[str(ep["episode"])].append((ep, log.parent))
        print(f"== {cond}: belief code {sorted(imported) or 'not loaded'}")
        if base in ("full", "advice", "evu", "state") and not all("/repo_s" in f for _, f in imported or [("", "")]):
            fails.append(f"{cond}: p2f code not from repo_s*: {sorted(imported)}")
        for ep in want:
            tag = f"{cond} ep {ep}"
            if len(eps[ep]) != 1 or "task_state_success" not in facts(eps[ep][0][0]):
                fails.append(f"{tag}: expected exactly one episode with metrics")
                continue
            episode, chunk = eps[ep][0]
            res = next((d for d in (chunk / "results").glob("*.json.gz")
                        if (d / "traces/0" / f"trace-episode_{ep}_0-0.txt").is_file()), None)
            paths = {u: res / "traces" / u / f"trace-episode_{ep}_0-{u}.txt" for u in ROLE} if res else {}
            if not paths or not all(p.is_file() for p in paths.values()):
                fails.append(f"{tag}: traces missing")
                continue
            tr = {}
            for uid, path in paths.items():
                with path.open(errors="replace", newline="") as f:
                    tr[uid] = f.read()
            tp = {uid: saved_prompts(res, uid, ep) for uid in ROLE}
            if not any(SEND.search(line) for line in episode["lines"]) and any(talks(t, include_fillers=True) for t in tr.values()):
                fails.append(f"{tag}: confirmed Talk in trace but no speech send logs")
            fails.extend(exact(episode["lines"], tr, tp, base, tag))
            fx = facts(episode)
            print("  counters", json.dumps({k: v for k, v in fx.items() if k not in ("task_state_success", "task_percent_complete")}))
    print("UNCHECKED: speech event IDs and request bodies at the API are absent from the logs; prompt checks use saved snapshots.")
    if fails:
        print("\n".join(["FAILURES:"] + fails))
    print("DELIVERY", "OK" if not fails else f"FAILED ({len(fails)})")
    sys.exit(bool(fails))


if __name__ == "__main__":
    main()
