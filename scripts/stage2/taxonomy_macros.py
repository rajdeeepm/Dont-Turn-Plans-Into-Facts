"""LaTeX macros for the PARTNR-Dialog failure taxonomy (outputs/partnr_dialog/taxonomy_test.json, written by
failure_taxonomy.py): totals per condition over the 8 planners, and the speech-act share of raw failures.

    python scripts/stage2/taxonomy_macros.py   # -> paper/acl/generated/taxonomy_macros.tex
"""

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
t = json.loads((ROOT / "outputs/partnr_dialog/taxonomy_test.json").read_text())
tot = {c: Counter() for c in ("raw", "prompt", "ours")}
for k, rows in t.items():
    c = k.split("/")[1]
    for r in rows.values():
        tot[c][r["category"]] += 1
name = {"plan_as_fact_done": "PlanDone", "own_false_done": "OwnDone", "wait_loop": "WaitLoop", "other_cap": "OtherCap",
        "failing_action_loop": "FailLoop", "feedback_loop": "FeedbackLoop"}
mac = {}
for c, cnt in tot.items():
    fails = sum(v for k, v in cnt.items() if k not in ("success", "crashed"))
    C = c.title()
    mac[f"Tax{C}Failures"] = str(fails)
    for k, n in name.items():
        mac[f"Tax{C}{n}"] = str(cnt[k])
    mac[f"Tax{C}SpeechShare"] = f"{100 * (cnt['plan_as_fact_done'] + cnt['wait_loop']) / fails:.0f}"
(ROOT / "paper/acl/generated/taxonomy_macros.tex").write_text(
    "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in sorted(mac.items())))
print(mac)
