"""Roadmap Stage 0 exit check on a smoke run (not scored; reads no success numbers).

    python3 s0_check.py <out dir>/<model> <conditions, comma-separated> <expected episode ids, comma-separated>

Fails unless, for every condition and every expected episode:
  * the run log and both agents' traces exist, the episode has a metrics block, and the planner imported p2f code from
    repo_s0 (method conditions);
  * every message an agent sent (its Talk[...] at step s, minus "I am listening.") appears EXACTLY ONCE as
    'Step s, <sender role>:' in the receiver's action trace, and exactly once in the receiver's saved talk prompt if it
    was sent before the receiver's last talk turn;
  * method conditions with a tracker (full, advice): the number of '[p2f] ingest' lines equals the number of such
    messages (each message reaches the tracker once); evu/state/raw: zero.
Prints the Stage 0 counters per episode (episode_log.py).
"""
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
    for m in re.finditer(r"Talk\[(.*?)\]\s*\nAssigned!.*?\n(?:.*\n)*?Current step is (\d+)", trace):
        txt = " ".join(m[1].strip().strip('"').split())
        if txt and txt.lower().rstrip(".") not in FILLER:
            out.append((int(m[2]), txt))
    return out


def count_msg(text: str, step: int, role: str) -> int:
    return len(re.findall(rf"Step {step}, {role}:", text))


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
        if base in ("full", "advice", "evu", "state") and not all("repo_s0" in f for _, f in imported or [("", "")]):
            fails.append(f"{cond}: p2f code not from repo_s0: {imported}")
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
            tp = {u: next((res / "prompts" / u).glob(f"prompts_message-episode_{ep}_0-{u}.txt"), None) for u in "01"}
            n_msgs = 0
            for sender, recv in (("0", "1"), ("1", "0")):
                sent = talks(tr[sender])
                n_msgs += len(sent)
                last = max([s for s, _ in talks(tr[recv])] or [0])
                talk_text = tp[recv].read_text(errors="replace") if tp[recv] else ""
                for s, t in sent:
                    a = count_msg(tr[recv], s, ROLE[sender])
                    b = count_msg(talk_text, s, ROLE[sender]) if s < last else 1
                    if a != 1 or b != 1:
                        fails.append(f"{cond} ep {ep} {sender}->{recv} step {s}: action prompt x{a}, talk prompt x{b}: {t[:60]}")
                print(f"  ep {ep} {sender}->{recv}: {len(sent)} messages checked")
            ing = len(re.findall(r"\[p2f\] ingest step=", "\n".join(eps[ep]["lines"])))
            exp = n_msgs if base in ("full", "advice") else 0
            if ing != exp:
                fails.append(f"{cond} ep {ep}: tracker ingested {ing} messages, expected {exp}")
            fx = facts(eps[ep])
            print("  counters", json.dumps({k: fx[k] for k in fx if k not in ("task_state_success", "task_percent_complete", "lines")}))
    print("\n".join(["FAILURES:"] + fails) if fails else "")
    print("DELIVERY", "OK" if not fails else f"FAILED ({len(fails)})")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
