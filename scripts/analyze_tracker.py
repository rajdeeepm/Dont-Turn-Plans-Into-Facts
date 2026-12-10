"""Intrinsic tracker table: per-message belief-update exact match, learned trackers vs. parser + rules.

Inputs: eval_tracker.py outputs (one per tracker), copied from the DL box.

    python scripts/analyze_tracker.py \
        --run tpl=outputs/tracker/tracker_eval_tpl.json --run nat=outputs/tracker/tracker_eval_nat.json
    # -> paper/acl/generated/tab_tracker.tex, tracker_macros.tex, tracker.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "paper/acl/generated"
SETS = [("dev_seen_wording", "Dev, training wordings", "DevSeen"),
        ("dev_unseen_wording", "Dev, held-out wordings", "DevUnseen"),
        ("test_templates", "Test, templates", "TestTpl"),
        ("test_natural", "Test, natural (Mistral)", "TestNat")]
LABEL = {"tpl": "Learned (templates)", "nat": "Learned (+ natural)"}
ACTS = ("report", "intention", "prediction", "request", "inference", "correction")


def pct(x: float | None) -> str:
    return "--" if x is None else f"{100 * x:.1f}"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", required=True, help="name=path to an eval_tracker.py JSON")
    args = ap.parse_args()
    runs = {k: json.loads(Path(v).read_text()) for k, v in (r.split("=", 1) for r in args.run)}
    # parser + rules is identical in every run (same parser, same messages): take it from the first that has it
    rules = next((r for r in runs.values() if any(k.endswith("/rules") for k in r)), {})
    cols = [("rules", "Parser + rules (ours)", "Rules", rules, "rules")] + \
           [(k, LABEL.get(k, k), k.capitalize(), r, "learned") for k, r in runs.items()]
    mac, out = {}, {}
    # two numbers per method: exact match of the whole change / world beliefs only (what plan-as-fact is about)
    lines = ["\\begin{tabular}{l" + "rr" * len(cols) + "}", "\\toprule",
             " & " + " & ".join(f"\\multicolumn{{2}}{{c}}{{{c[1]}}}" for c in cols) + " \\\\",
             "Messages & " + " & ".join(["Exact & World"] * len(cols)) + " \\\\", "\\midrule"]
    for s, sname, st in SETS:
        cells, n = [], None
        for key, _, ct, res, method in cols:
            full = res.get(f"{s}/{method}")
            r = full and full.get("all")
            cells += [pct(r["exact"]), pct(r["world"])] if r else ["--", "--"]
            if not r:
                continue
            n = r["n"]
            mac[f"Tr{ct}{st}"], mac[f"Tr{ct}{st}World"] = pct(r["exact"]), pct(r["world"])
            out[f"{s}/{key}"] = full
            for a in ACTS:
                if a in full:
                    mac[f"Tr{ct}{st}{a.capitalize()}"] = pct(full[a]["exact"])
        if n:
            mac[f"TrN{st}"] = f"{n:,}"
        lines.append(f"{sname} ($n{{=}}{n or '--'}$) & " + " & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    GEN.mkdir(parents=True, exist_ok=True)
    (GEN / "tab_tracker.tex").write_text("\n".join(lines) + "\n")
    (GEN / "tracker_macros.tex").write_text(
        "".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in sorted(mac.items())))
    (GEN / "tracker.json").write_text(json.dumps(out, indent=1))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
