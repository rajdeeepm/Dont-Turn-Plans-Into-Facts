"""Extract every delivered inter-agent message from EnactToM runs (stdlib only; runs on the DL box).

Messages reach a planner as "Agent_k said: <text>" inside its observation (and, in the `ours`
condition, followed by "[speech act: ...]"). Few-shot examples in the prompt use "Your teammate said:",
so they are not matched. Each prompt file is one receiving agent's whole episode.

    python3 scripts/stage2/enacttom_messages.py <results_dir> <out.jsonl>
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

MSG = re.compile(r"Agent_(\d+) said: (.*?)(?:\s+\[speech act: ([A-Z ]+?)\s*(?:\(|\]).*)?$")


def main(results: str, out: str) -> None:
    rows = []
    for summ in Path(results).glob("*/*/*/*/results/benchmark_summary.json"):
        model, cond, split, task = summ.parts[-6], summ.parts[-5], summ.parts[-4], summ.parts[-3]
        res = (json.loads(summ.read_text()).get("results") or [{}])[0]
        ev = res.get("evaluation") or {}
        for pf in summ.parent.glob("*/prompts/*/*.txt"):
            receiver = pf.parent.name
            seen = set()
            for line in pf.read_text(errors="replace").splitlines():
                i = line.find("Agent_")
                if " said: " not in line or i < 0:
                    continue
                m = MSG.search(line[i:].strip())
                if not m or m.group(2) in ("{message}",):
                    continue
                key = (m.group(1), m.group(2))
                if key in seen:  # the same message can be echoed in later turns of the prompt
                    continue
                seen.add(key)
                rows.append({"model": model, "cond": cond, "split": split, "task": task,
                             "category": res.get("category"), "receiver": receiver, "sender": m.group(1),
                             "text": m.group(2).strip(), "act": (m.group(3) or "").strip().lower() or None,
                             "success": bool(res.get("success")), "progress": ev.get("percent_complete")})
    Path(out).write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"{len(rows)} messages from {len({(r['model'], r['cond'], r['split'], r['task']) for r in rows})} runs -> {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
