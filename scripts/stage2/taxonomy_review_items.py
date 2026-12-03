"""Evidence excerpts for the blind human check of the rule-based PARTNR-Dialog failure taxonomy (runs on the DL box).

For each sampled failed episode (data/natural_dialogue/taxonomy_validation_sample.json) it writes the task, the
outcome (stopped early vs. ran out of budget) and, for each agent, its Done[] thoughts and its last steps (thought,
action, whether the action succeeded). The rule's label is NOT included, so reviewers judge independently.

    python3 repo/scripts/stage2/taxonomy_review_items.py stage2/results_dialog sample.json > review_items.json
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from failure_taxonomy import ANSI, find_traces, steps  # noqa: E402

TAIL = 8


def clip(t: str, n: int = 320) -> str:
    t = " ".join(t.split())
    return t if len(t) <= n else t[: n - 1] + "…"


def main() -> None:
    root, sample = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
    items = []
    for i, s in enumerate(sample):
        tr = find_traces(root, s["model"], s["cond"], s["episode"])
        task, agents = "", []
        for p in tr:
            text = ANSI.sub("", p.read_text(errors="replace"))
            if not task:
                task = next((l.split(":", 1)[1].strip() for l in text.splitlines() if l.startswith("Task:")), "")
            st = steps(text)
            agents.append({
                "agent": "Agent A" if p.name.endswith("-0.txt") else "Agent B",
                "done": [clip(x["thought"]) for x in st if x["action"] == "Done"][-2:],
                "tail": [{"thought": clip(x["thought"], 220), "action": f"{x['action']}[{x['args'][:80]}]",
                          "ok": x["ok"]} for x in st[-TAIL:]],
                "n_steps": len(st)})
        outcome = "stopped early (both agents called Done, task incomplete)" if s["label"] in (
            "plan_as_fact_done", "own_false_done") else "ran out of its replanning budget"
        items.append({"id": f"t{i + 1:03d}", "task": task, "outcome": outcome, "agents": agents})
    json.dump(items, sys.stdout, separators=(",", ":"))


if __name__ == "__main__":
    main()
