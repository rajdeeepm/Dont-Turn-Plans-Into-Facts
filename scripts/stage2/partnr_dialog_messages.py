"""What the PARTNR-Dialog agents actually said: every `Talk` action, per model x condition x episode.

Runs on the DL box over the planner_demo logs (no model calls). Each message gets surface tags
(several may apply): plan ("I will ..."), request ("could you ..."), completion claim ("I have placed ..."),
question; the protocol filler "I am listening." is counted separately and excluded from the shares.

    python3 scripts/stage2/partnr_dialog_messages.py > outputs/partnr_dialog/messages.jsonl
    python3 scripts/stage2/partnr_dialog_messages.py --stats outputs/partnr_dialog/messages.jsonl
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(os.environ.get("ROOT", f"/mnt/brain5/scratch/{os.environ.get('USER', 'rajdeepm')}/cse595_project"))
TALK = re.compile(r"^\[DEBUG\] Now Executing: \{(\d+): \('Talk', 'agent_\d+<\|SEP\|>(.*?)', None\)\}")
EP = re.compile(r"Metrics For Run 0 Episode (\d+):")
TAGS = {
    "plan": re.compile(r"\b(i will|i'll|i am going to|i'm going to|let me|i plan to|i can (?:take|handle|move|get))\b", re.I),
    "request": re.compile(r"\b(could you|can you|would you|please|you (?:should|could|can) |help me)\b", re.I),
    "claim": re.compile(r"\b(i(?:'ve| have) (?:placed|moved|put|picked|found|turned|opened|closed|filled|cleaned|"
                        r"completed|finished|done)|(?:is|are) (?:now )?(?:on|in) the|done\b|completed\b|finished\b)", re.I),
    "question": re.compile(r"\?"),
}
FILLER = re.compile(r"^\s*i(?: am|'m) listening\.?\s*$", re.I)


def extract() -> None:
    for log in sorted((ROOT / "stage2/results_dialog").glob("*/*/*/run.log")):
        model, cond = log.parts[-4], log.parts[-3]
        pending = []
        for line in log.read_text(errors="replace").splitlines():
            line = re.sub(r"\x1b\[[0-9;]*m", "", line)
            m = TALK.match(line)
            if m:
                pending.append((int(m.group(1)), m.group(2).encode().decode("unicode_escape").strip()))
                continue
            m = EP.search(line)
            if m:
                for agent, text in pending:
                    filler = bool(FILLER.match(text))
                    tags = [] if filler else [k for k, rx in TAGS.items() if rx.search(text)]
                    print(json.dumps({"model": model, "cond": cond, "episode": int(m.group(1)), "agent": agent,
                                      "text": text, "filler": filler, "tags": tags}))
                pending = []


def stats(path: str) -> None:
    rows = [json.loads(l) for l in open(path)]
    by = defaultdict(list)
    for r in rows:
        by[(r["model"], r["cond"])].append(r)
    out = {}
    for (m, c), rs in sorted(by.items()):
        real = [r for r in rs if not r["filler"]]
        eps = {r["episode"] for r in rs}
        d = {"messages_per_episode": round(len(real) / max(1, len(eps)), 2),
             "filler_share": round(1 - len(real) / max(1, len(rs)), 3), "n_messages": len(real)}
        for k in TAGS:
            d[f"{k}_share"] = round(sum(k in r["tags"] for r in real) / max(1, len(real)), 3)
        d["untagged_share"] = round(sum(not r["tags"] for r in real) / max(1, len(real)), 3)
        out[f"{m}/{c}"] = d
        print(m, c, d)
    Path(path).with_name("message_stats.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    stats(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[1] == "--stats" else extract()
