"""Thinking mode on vs off: does reasoning alone remove plan-as-fact errors, and does the layer still help?

Compares <model> (thinking off) with <model>-think on the same (variant, condition, question) items:
high-load test probes, the wording-robustness set, and test rollouts (the 300-variant subset).
The parser of `ours` stays fixed (thinking off, grammar) in both arms; only the planner thinks.

    python scripts/analyze_thinking.py   # -> paper/acl/generated/tab_thinking.tex, thinking_macros.tex
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from p2f.eval.metrics import paired_diff, probe_frame, rollout_frame
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import Variant

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "paper/acl/generated"
MODELS = {"qwen35_9b": ("Qwen3.5-9B", "Qwen"), "gemma4_12b": ("Gemma-4-12B", "Gemma")}
CONDS = [("raw_history", "Raw history", "Raw"), ("speech_act_prompt", "Speech-act prompt", "Sap"),
         ("tagged_memory", "Tagged memory", "Tag"), ("evu_prompt", "EVU prompt", "Evu"),
         ("coop_rules_prompt", "Coop.\\ rules", "Coop"), ("ours", "\\textbf{Ours}", "Ours"),
         ("ours_notype", "\\quad $-$ act types", "Notype")]


def load(run: str, kind: str, V: dict) -> pd.DataFrame:
    p = ROOT / "outputs" / run / f"{kind}.jsonl"
    if not p.exists():
        return pd.DataFrame()
    rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
    f = probe_frame(rows, V) if kind.startswith("probes") else rollout_frame(rows, V)
    return f[f.split == "test"] if "split" in f else f


def matched(off: pd.DataFrame, on: pd.DataFrame, key: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    if off.empty or on.empty:
        return off.iloc[0:0], on.iloc[0:0]
    k = off[key].merge(on[key]).drop_duplicates()
    return off.merge(k), on.merge(k)


def pct(x: float) -> str:
    return "--" if x is None or np.isnan(x) else f"{100 * x:.1f}"


def main() -> None:
    V = {v.id: v for f in ("variants.jsonl", "variants_high.jsonl", "variants_wording.jsonl")
         for v in load_jsonl(ROOT / f"data/scenarios/{f}", Variant)}
    macros, cov = {}, {}
    table = {}
    for m, (mname, mt) in MODELS.items():
        pk = ["variant", "condition", "q"]
        hi_off, hi_on = matched(load(m, "probes_high", V), load(f"{m}-think", "probes_high", V), pk)
        w_off, w_on = matched(load(m, "probes_wording", V), load(f"{m}-think", "probes_wording", V), pk)
        r_off, r_on = matched(load(m, "rollouts", V), load(f"{m}-think", "rollouts", V), ["variant", "condition"])
        # wording set: belief questions only, as in tab_wording
        w_off, w_on = (d[d.q.isin(["q_loc", "q_done"])] if not d.empty else d for d in (w_off, w_on))
        cov[m] = {"probes_high_items": len(hi_on), "wording_items": len(w_on), "rollouts": len(r_on)}
        table[m] = {}
        for c, _, ct in CONDS:
            row = {}
            for arm, hi, w, r in (("off", hi_off, w_off, r_off), ("on", hi_on, w_on, r_on)):
                h, ww, rr = hi[hi.condition == c], w[w.condition == c], r[r.condition == c]
                row[arm] = {"paf_high": h.plan_as_fact.mean(), "fam_err_high": 1 - h.correct_family.mean(),
                            "paf_wording": ww.plan_as_fact.mean(), "success": rr.success.mean(),
                            "false_done": rr.false_done.mean()}
            table[m][c] = row
            for k in ("paf_wording", "success", "false_done"):
                for arm in ("off", "on"):
                    macros[f"Th{k.replace('_', '').capitalize()}{ct}{mt}{arm.capitalize()}"] = pct(row[arm][k])
        # the two questions the arm answers, as paired differences with base-level bootstrap CIs
        for name, d, col in (("Wording", w_on, "plan_as_fact"), ("High", hi_on, "plan_as_fact"),
                             ("Fam", hi_on.assign(err=1 - hi_on.correct_family) if not hi_on.empty else hi_on, "err"),
                             ("Succ", r_on, "success"), ("Fd", r_on, "false_done")):
            if d.empty:
                continue
            mu, lo, hi = paired_diff(d, col, "ours", "raw_history")
            macros[f"ThDiff{name}{mt}"] = f"{pct(mu)} [{pct(lo)}, {pct(hi)}]"
        # thinking alone: raw history, on vs off, same items
        both = pd.concat([w_off[w_off.condition == "raw_history"].assign(condition="off"),
                          w_on[w_on.condition == "raw_history"].assign(condition="on")])
        if not both.empty:
            mu, lo, hi = paired_diff(both, "plan_as_fact", "on", "off")
            macros[f"ThRawOnMinusOff{mt}"] = f"{pct(mu)} [{pct(lo)}, {pct(hi)}]"

    lines = ["\\begin{tabular}{l" + "rr" * 3 * len(MODELS) + "}", "\\toprule",
             " & " + " & ".join(f"\\multicolumn{{6}}{{c}}{{{n}}}" for n, _ in MODELS.values()) + " \\\\",
             " & " + " & ".join("\\multicolumn{2}{c}{PaF wording$\\downarrow$} & \\multicolumn{2}{c}{Success$\\uparrow$} & "
                                "\\multicolumn{2}{c}{False done$\\downarrow$}" for _ in MODELS) + " \\\\",
             "Condition & " + " & ".join(["off & on"] * 3 * len(MODELS)) + " \\\\", "\\midrule"]
    for c, cname, _ in CONDS:
        cells = []
        for m in MODELS:
            for k in ("paf_wording", "success", "false_done"):
                cells += [pct(table[m][c]["off"][k]), pct(table[m][c]["on"][k])]
        lines.append(f"{cname} & " + " & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    GEN.mkdir(parents=True, exist_ok=True)
    (GEN / "tab_thinking.tex").write_text("\n".join(lines) + "\n")
    (GEN / "thinking_macros.tex").write_text("".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in macros.items()))
    (GEN / "thinking.json").write_text(json.dumps({"coverage": cov, "table": table}, indent=1, default=float))
    print(json.dumps(cov))
    for m in MODELS:
        print(m)
        for c, _, _ in CONDS:
            r = table[m][c]
            print(f"  {c:18s} " + "  ".join(f"{k}: {pct(r['off'][k]):>5} -> {pct(r['on'][k]):>5}"
                                            for k in ("paf_high", "paf_wording", "fam_err_high", "success", "false_done")))
    print({k: v for k, v in macros.items() if "Diff" in k or "OnMinus" in k})


if __name__ == "__main__":
    main()
