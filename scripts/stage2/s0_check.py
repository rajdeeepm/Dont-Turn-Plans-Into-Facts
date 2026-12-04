"""Roadmap Stage 0 exit check on a smoke run (not scored; reads no success numbers).

For each condition and episode: every message the partner sent (its Talk[...] actions, minus the protocol filler "I am
listening.") must appear in the receiver's action-prompt trace, and every partner message sent before the receiver's last
talk turn must appear in the receiver's saved talk prompt. Also prints the Stage 0 counters per episode
(episode_log.py) and which belief code each run imported.

    python3 s0_check.py <smoke dir>/<model>
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from episode_log import ANSI, episodes, facts  # noqa: E402

FILLER = {"i am listening", "i'm listening"}


def talks(trace: str) -> list:
    """(step, text) of this agent's own Talk[...] actions (text normalized)."""
    out = []
    for m in re.finditer(r"Talk\[(.*?)\]\s*\nAssigned!.*?\n(?:.*\n)*?Current step is (\d+)", trace):
        txt = " ".join(m[1].strip().strip('"').split())
        if txt.lower().rstrip(".") not in FILLER:
            out.append((int(m[2]), txt))
    return out


def norm(s: str) -> str:
    return " ".join(re.sub(r'["\\]', " ", s).split()).lower()


def main() -> None:
    root, bad = Path(sys.argv[1]), 0
    for cond_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        for chunk in sorted(cond_dir.iterdir()):
            res = next(chunk.glob("results/*.json.gz"), None)
            if res is None:
                continue
            log = (chunk / "run.log").read_text(errors="replace")
            imported = sorted(set(re.findall(r"\[p2f\] full_belief (\S+) mode=\S+ file=(\S+)", ANSI.sub("", log))))
            print(f"== {cond_dir.name} {chunk.name} belief code: {imported or 'not loaded'}")
            for f in sorted((res / "traces" / "0").glob("trace-episode_*-0.txt")):
                ep = re.search(r"episode_(\d+)_", f.name)[1]
                tr = {u: (res / "traces" / u / f"trace-episode_{ep}_0-{u}.txt").read_text(errors="replace") for u in "01"}
                talk_prompt = {u: next((res / "prompts" / u).glob(f"prompts_message-episode_{ep}_0-{u}.txt"), None)
                               for u in "01"}
                for sender, recv in (("0", "1"), ("1", "0")):
                    sent = talks(tr[sender])
                    action = norm(tr[recv])
                    tp = norm(talk_prompt[recv].read_text(errors="replace")) if talk_prompt[recv] else ""
                    last_talk = max([s for s, _ in talks(tr[recv])] or [0])
                    miss_a = [t for s, t in sent if norm(t)[:60] not in action]
                    miss_t = [t for s, t in sent if s < last_talk and norm(t)[:60] not in tp]
                    ok = not miss_a and not miss_t
                    bad += not ok
                    print(f"  ep {ep} agent {sender}->{recv}: sent {len(sent)}, missing from action prompt "
                          f"{len(miss_a)}, missing from talk prompt {len(miss_t)} {'OK' if ok else 'FAIL'}")
                    for t in (miss_a + miss_t)[:2]:
                        print("     missing:", t[:100])
            for e in episodes(log):
                fx = facts(e)
                print("  counters", json.dumps({k: fx[k] for k in fx if k not in ("task_state_success", "task_percent_complete")}))
    print("DELIVERY", "OK" if not bad else f"FAILED in {bad} sender->receiver pairs")


if __name__ == "__main__":
    main()
