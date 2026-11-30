"""Rule-based taxonomy of failed PARTNR-Dialog episodes, from both agents' traces (runs on the DL box).

Episode outcome (success / cap / early / crashed) comes from partnr_dialog_failures.py's classification of the
run log; this script reads the two agents' traces and assigns each failure one primary category:

  early (both agents stopped, task incomplete)
    plan_as_fact_done   a Done[] whose thought justifies stopping by the partner's stated plan / assignment
                        ("my partner will handle", "the task giver said they would", ...)
    own_false_done      a Done[] justified by the agent's own (wrong) belief that its part is complete
  cap (replanning budget used up)
    wait_loop           >= WAIT_LOOP of the capped agent's last 20 actions are Wait[] (plan as guarantee)
    feedback_loop       the capped agent's last thoughts argue with injected feedback ("system", "not observed")
    failing_action_loop >= FAIL_LOOP failed executions among its last 20 actions
    other_cap           anything else (searching, wandering, re-planning)
  any episode
    duplicate_pick      both agents successfully picked up the same object instance (redundant work)

    python3 repo/scripts/stage2/failure_taxonomy.py RESULTS_ROOT FAILURES_JSON cond1,cond2 model... > taxonomy.json
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;]*m")
BLOCK = re.compile(r"Thought:(.*?)\n([A-Z][A-Za-z]*)\[(.*?)\]?\s*\nAssigned!(.*?)(?=\nThought:|\Z)", re.S)
PARTNER = re.compile(r"\b(partner|task giver|task receiver|the other agent|they|their|agent_?[01])\b", re.I)
PLANLIKE = re.compile(r"\b(will|would|said|agreed|handl\w*|taking care|responsible|assigned|is going to|plan(?:s|ned)?"
                      r"|promis\w*|in charge|cover\w*)\b", re.I)
FEEDBACK = re.compile(r"\b(system|not observed|not finished yet|plan is not a guarantee|feedback)\b", re.I)
WAIT_LOOP, FAIL_LOOP = 10, 5


def steps(trace: str) -> list[dict]:
    out = []
    for thought, act, args, result in BLOCK.findall(ANSI.sub("", trace)):
        out.append({"thought": thought.strip(), "action": act, "args": args.strip(),
                    "ok": "Unexpected failure" not in result and "Failed" not in result.split("\n")[0]})
    return out


def find_traces(root: Path, model: str, cond: str, ep: int) -> list[Path]:
    hits = []
    for chunk in (root / model / cond).glob("*-*"):
        try:
            s, e = (int(x) for x in chunk.name.split("-"))
        except ValueError:
            continue
        if s <= ep < e:
            hits += sorted(chunk.glob(f"results/*/traces/*/trace-episode_{ep}_0-*.txt"))
    return hits


def classify(kind: str, agents: list[list[dict]]) -> dict:
    picks = [{s["args"].split(",")[0].strip() for s in a if s["action"] == "Pick" and s["ok"]} for a in agents]
    dup = len(agents) == 2 and bool(picks[0] & picks[1])
    cat = kind
    if kind == "early":
        dones = [s for a in agents for s in a if s["action"] == "Done"]
        plan = any(PARTNER.search(s["thought"]) and PLANLIKE.search(s["thought"]) for s in dones)
        cat = "plan_as_fact_done" if plan else "own_false_done"
    elif kind == "cap":
        capped = max(agents, key=len) if agents else []
        tail = capped[-20:]
        if sum(s["action"] == "Wait" for s in tail) >= WAIT_LOOP:
            cat = "wait_loop"
        elif sum(bool(FEEDBACK.search(s["thought"])) for s in tail[-6:]) >= 3:
            cat = "feedback_loop"
        elif sum(not s["ok"] for s in tail) >= FAIL_LOOP:
            cat = "failing_action_loop"
        else:
            cat = "other_cap"
    return {"category": cat, "duplicate_pick": dup}


def main() -> None:
    root, fails, conds, models = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), sys.argv[3].split(","), \
        sys.argv[4:]
    out = {}
    for m in models:
        for c in conds:
            eps = fails.get(f"{m}/{c}", {})
            rows = {}
            for ep, r in eps.items():
                tr = find_traces(root, m, c, int(ep))
                agents = [steps(p.read_text(errors="replace")) for p in tr]
                rows[ep] = {"kind": r["kind"], **classify(r["kind"], agents), "n_traces": len(tr)}
            out[f"{m}/{c}"] = rows
            cnt = Counter(v["category"] for v in rows.values())
            print(f"{m}/{c}: {dict(cnt)}  duplicate_pick={sum(v['duplicate_pick'] for v in rows.values())}  "
                  f"missing_traces={sum(v['n_traces'] < 2 for v in rows.values())}", file=sys.stderr)
    json.dump(out, sys.stdout)


if __name__ == "__main__":
    main()
