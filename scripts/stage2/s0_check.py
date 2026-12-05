"""Roadmap Stage 0 exit check on a smoke run (not scored; reads no success numbers).

    python3 s0_check.py <out dir>/<model> <conditions, comma-separated> <expected episode ids, comma-separated>

Fails unless, for every condition and every expected episode:
  * the run log and both agents' traces exist, the episode has a metrics block, and the planner imported p2f code from
    repo_s0 (method conditions);
  * every message an agent sent (its Talk[...] at step s, minus "I am listening.") appears EXACTLY ONCE as
    'Step s+1, <sender role>:' (the receiver reads it on its next step) in the receiver's action trace, and exactly once
    in the receiver's last saved talk prompt (prompts/<uid>/episode_<ep>_0/<step>-prompts_message-<uid>.txt) if it arrived
    by the receiver's last talk turn (later messages cannot be in any talk prompt); unparsed Talk actions are not messages;
  * method conditions with a tracker (full, advice): the number of '[p2f] ingest' lines equals the number of such
    messages (each message reaches the tracker once); evu/state/raw: zero.
Prints the Stage 0 counters per episode (episode_log.py).
"""
import ast
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from episode_log import ANSI, episodes, facts  # noqa: E402

FILLER = {"i am listening", "i'm listening"}
ROLE = {"0": "task receiver", "1": "task giver"}


def talks(trace: str) -> list:
    """(step, text) of this agent's own non-filler Talk[...] actions."""
    out = []
    for m in re.finditer(r"Talk\[((?:(?!Assigned!|\nTalk\[).)*?)\]\s*\nAssigned!Result: Success, your message has been delivered!"
                         r"(?:(?!Talk\[).)*?Current step is (\d+)",  # one Talk, its own result (review 04)
                         trace, re.S):  # only messages the simulator confirms as sent (not an unparsed Talk)
        raw = m[1].strip().strip('"')  # raw text: blank lines inside a message matter for same()
        if " ".join(raw.split()).lower().rstrip(".") not in FILLER:  # an EMPTY message (answer dropped) is still sent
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


def exact(lines: list, tr: dict, tp: dict, base: str, tag: str) -> list:
    """Exact payload check (patch_s0g logs). Every speech event the simulator emitted ('[p2f] speech sent') is read
    once by the OTHER robot ('[p2f] speech read', same sha), unless that robot never planned again after it; each read
    shows up exactly once, character for character ('Step s, <role>:""<text>""'), in the receiver's action trace and,
    if s <= the receiver's last scheduled talk turn, in its last talk prompt; tracker arms (full, advice) ingest each
    non-filler read once, at that step, from that sender; a read with no matching send fails."""
    fails, sent, reads, plans, stop = [], [], [], {"0": [], "1": []}, {}
    for i, l in enumerate(lines):
        l = l[l.find("[p2f] "):] if "[p2f] " in l else l  # another print may have left the line open
        if m := re.match(r"\[p2f\] speech sent from=agent_(\d+) sha=(\w+) text=(.*)$", l):
            sent.append((i, m[1], m[2], ast.literal_eval(m[3])))
        elif m := re.match(r"\[p2f\] speech read uid=(\d+) from=(.+?) sha=(\w+) step=(\d+)", l):
            frm_ = re.fullmatch(r"agent_(\d+)", m[2])  # the planner logs the sender before naming its role
            reads.append((i, m[1], ROLE[frm_[1]] if frm_ else m[2], m[3], int(m[4])))
        elif m := re.match(r"\[p2f\] delivered step=\d+ uid=(\d+)", l):
            plans[m[1]].append(i)
        elif m := re.match(r"\[p2f\] stop uid=(\d+)", l):
            stop.setdefault(m[1], i)
    text_of = {sha: t for _, _, sha, t in sent}
    used, late = set(), set()
    for i, frm, sha, t in sent:
        to = "1" if frm == "0" else "0"
        hit = [r for r in reads if r[1] == to and r[2] == ROLE[frm] and r[3] == sha and r[0] > i and r[0] not in used]
        if hit:
            used.add(hit[0][0])
        elif any(j > i for j in plans[to]):
            fails.append(f"{tag} {frm}->{to}: sent but never read: {t[:60]!r}")
    for i, uid, role, sha, step in reads:
        if i not in used:
            fails.append(f"{tag} uid {uid} step {step}: read with no matching send (duplicate or stale): sha {sha}")
            continue
        if uid in stop and i > stop[uid]:  # the receiver had already stopped (Done or a cap): it never plans again,
            late.add(i)                    # so the message reaches no prompt and no tracker; counted, not a fault
            continue
        t = text_of[sha]
        line = f'Step {step}, {role}:""{t}""'
        a = tr[uid].count(line)
        last = {"0": 6, "1": 5}[uid]
        b = (tp[uid].read_text(errors="replace").count(line) if tp[uid] else 0) if step <= last else 1
        if a != 1 or b != 1:
            fails.append(f"{tag} uid {uid} step {step}: exact text in action trace x{a}, talk prompt x{b}: {t[:60]!r}")
        if base in ("full", "advice") and t.strip().strip('"').lower().rstrip(".") not in FILLER:
            k = sum(1 for l in lines if f"[p2f] ingest step={step} src={role} text=" in l
                    and ast.literal_eval(l.split(" text=", 1)[1]) == t[:60])
            if k != 1:
                fails.append(f"{tag} uid {uid} step {step}: tracker ingested it x{k}: {t[:60]!r}")
    n_ing = sum(1 for l in lines if "[p2f] ingest step=" in l)
    exp = sum(1 for i, uid, role, sha, step in reads if i in used and i not in late and text_of[sha].strip().strip('"').lower().rstrip(".")
              not in FILLER) if base in ("full", "advice") else 0
    if n_ing != exp:
        fails.append(f"{tag}: tracker ingested {n_ing} messages in total, expected {exp}")
    print(f"  {tag}: exact check, {len(sent)} events sent, {len(reads)} read, {len(late)} read by a stopped robot")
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
        text = "".join(ANSI.sub("", l.read_text(errors="replace")) for l in logs)
        imported = sorted(set(re.findall(r"\[p2f\] full_belief (\S+) mode=\S+ file=(\S+)", text)))
        print(f"== {cond}: belief code {imported or 'not loaded'}")
        if base in ("full", "advice", "evu", "state") and not all("/repo_s" in f for _, f in imported or [("", "")]):
            fails.append(f"{cond}: p2f code not from repo_s*: {imported}")
        eps = {str(e["episode"]): e for e in episodes(text)}
        for ep in want:
            if ep not in eps or "task_state_success" not in facts(eps[ep]):
                fails.append(f"{cond} ep {ep}: no metrics block")
                continue
            res = next((d for l in logs for d in l.parent.glob("results/*.json.gz")
                        if (d / "traces/0" / f"trace-episode_{ep}_0-0.txt").exists()), None)
            if res is None:
                fails.append(f"{cond} ep {ep}: traces missing")
                continue
            tr = {u: (res / "traces" / u / f"trace-episode_{ep}_0-{u}.txt").read_text(errors="replace") for u in "01"}
            tp = {u: max((res / "prompts" / u / f"episode_{ep}_0").glob(f"*-prompts_message-{u}.txt"),
                         key=lambda f: int(f.name.split("-")[0]), default=None) for u in "01"}
            if any(l.startswith("[p2f] speech sent") for l in eps[ep]["lines"]):  # patch_s0g runs: exact payloads
                fails += exact(eps[ep]["lines"], tr, tp, base, f"{cond} ep {ep}")
                fx = facts(eps[ep])
                print("  counters", json.dumps({k: fx[k] for k in fx if k not in ("task_state_success", "task_percent_complete", "lines")}))
                continue
            n_msgs = 0
            for sender, recv in (("0", "1"), ("1", "0")):
                sent = talks(tr[sender])
                n_msgs += len(sent)
                last = {"0": 6, "1": 5}[recv]  # last scheduled talk turn (LLawCo: agent 0 at 2/4/6, agent 1 at 1/3/5);
                # a Talk the planner chooses later is sent as an action and never builds a talk prompt
                talk_text = tp[recv].read_text(errors="replace") if tp[recv] else ""
                ents_a, ents_t = entries(tr[recv]), entries(talk_text)
                if not talk_text:
                    fails.append(f"{cond} ep {ep}: no saved talk prompt for agent {recv}")
                for s, t in sent:
                    a = count_msg(ents_a, s + 1, ROLE[sender], t)
                    b = count_msg(ents_t, s + 1, ROLE[sender], t) if s + 1 <= last else 1  # read before its last talk turn
                    if base in ("full", "advice"):  # this exact message reached the tracker once
                        ing = [(int(m[1]), m[2], norm(ast.literal_eval(m[3])))
                               for m in re.finditer(r"\[p2f\] ingest step=(\d+) src=(.*?) text=(.*)", "\n".join(eps[ep]["lines"]))]
                        k = sum(1 for st, src, x in ing if st == s + 1 and src == ROLE[sender] and norm(t).startswith(x[:40]))
                        if k != 1:
                            fails.append(f"{cond} ep {ep} {sender}->{recv} step {s}: tracker ingested it x{k}: {t[:60]}")
                    if a != 1 or b != 1:
                        fails.append(f"{cond} ep {ep} {sender}->{recv} step {s}: action prompt x{a}, talk prompt x{b}: {t[:60]}")
                # no re-delivery at ANY later step (a stale observation re-sent old speech, smoke s2): every copy of a
                # sender's text in the receiver's trace must match one sent message
                got = collections.Counter(b for _, r, b in ents_a if r == ROLE[sender] and b.strip(" .") not in FILLER)
                for body in got:
                    n_sent = sum(1 for _, t in sent if same(body, t))
                    if got[body] != n_sent:
                        fails.append(f"{cond} ep {ep} {sender}->{recv}: text received x{got[body]}, sent x{n_sent}: {body[:60]}")
                print(f"  ep {ep} {sender}->{recv}: {len(sent)} messages checked")
            ing = len(re.findall(r"\[p2f\] ingest step=", "\n".join(eps[ep]["lines"])))
            exp = n_msgs if base in ("full", "advice") else 0
            if ing != exp:  # nothing extra (no duplicates, no messages that were never sent)
                fails.append(f"{cond} ep {ep}: tracker ingested {ing} messages in total, expected {exp}")
            fx = facts(eps[ep])
            print("  counters", json.dumps({k: fx[k] for k in fx if k not in ("task_state_success", "task_percent_complete", "lines")}))
    print("\n".join(["FAILURES:"] + fails) if fails else "")
    print("DELIVERY", "OK" if not fails else f"FAILED ({len(fails)})")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
