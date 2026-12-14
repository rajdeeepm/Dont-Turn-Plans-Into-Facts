"""Generate LaTeX tables and number macros for the report from experiment outputs.

    python scripts/make_tables.py --split test --out paper/acl/generated

Writes:
  tab_probes.tex    belief-probe metrics per model x condition x load
  tab_rollouts.tex  rollout metrics per model x condition
  tab_parser.tex    parser accuracy
  macros.tex        \\newcommand values used in the text (e.g. \\PafRawHighQwen)
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from p2f.eval.metrics import (bootstrap_mean, load_results, paired_diff, parser_frame, probe_frame,
                              rollout_frame)
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import Variant

MODELS = {"qwen35_9b": "Qwen3.5-9B", "gemma4_12b": "Gemma-4-12B"}
MACRO_MODEL = {"qwen35_9b": "Qwen", "gemma4_12b": "Gemma"}
CONDS = [("raw_history", "Raw history"), ("speech_act_prompt", "Speech-act prompt"),
         ("tagged_memory", "Tagged memory"), ("evu_prompt", "EVU prompt"), ("coop_rules_prompt", "Coop.\\ rules"),
         ("simtom_prompt", "SimToM"),
         ("ours", "\\textbf{Ours}"), ("ours_notype", "\\quad $-$ act types"), ("ours_gold", "\\quad + gold acts"),
         ("ours_notype_guided", "\\quad $-$ act types, + guidance"), ("oracle_state", "Oracle state")]
MACRO_COND = {"raw_history": "Raw", "speech_act_prompt": "Sap", "tagged_memory": "Tag", "evu_prompt": "Evu",
              "coop_rules_prompt": "Coop", "simtom_prompt": "Simtom", "ours": "Ours", "ours_notype": "NoType", "ours_gold": "Gold",
              "ours_notype_guided": "NoTypeGuided", "oracle_state": "Oracle"}


def pct(x: float) -> str:
    return "--" if x is None or np.isnan(x) else f"{100 * x:.1f}"


def load_all(results: Path, data: Path, split: str):
    variants = {v.id: v for f in ("variants.jsonl", "variants_high.jsonl", "variants_wording.jsonl") if (data / f).exists()
                for v in load_jsonl(data / f, Variant)}
    probes, rolls = [], []
    for m in MODELS:
        for suffix in ("", "_high", "_wording"):
            for kind, acc in (("probes", probes), ("rollouts", rolls)):
                p = results / m / f"{kind}{suffix}.jsonl"
                if p.exists():
                    acc += load_results(p)
    pdf, rdf = probe_frame(probes, variants), rollout_frame(rolls, variants)
    if split != "all":
        pdf = pdf[pdf.split == split] if not pdf.empty else pdf
        rdf = rdf[rdf.split == split] if not rdf.empty else rdf
    wdf = pdf[pdf.vset == "wording"] if not pdf.empty else pdf
    pdf = pdf[pdf.vset == "main"] if not pdf.empty else pdf
    return pdf, rdf, parser_frame(probes, variants), wdf


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test")
    ap.add_argument("--results", default="outputs")
    ap.add_argument("--data", default="data/scenarios")
    ap.add_argument("--out", default="paper/acl/generated")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    pdf, rdf, pf, wdf = load_all(Path(args.results), Path(args.data), args.split)
    macros: list[str] = []

    def macro(name: str, value: str) -> None:
        macros.append(f"\\newcommand{{\\{name}}}{{{value}}}")

    # ---------------- probe table
    core = pdf[pdf.q.isin(["q_loc", "q_done"])] if not pdf.empty else pdf
    loads = [ld for ld in ("low", "high") if not core.empty and ld in set(core.load)]
    cols = [("correct", "Acc.$\\uparrow$"), ("unsupported", "Unsup.$\\downarrow$"),
            ("plan_as_fact", "PaF$\\downarrow$"), ("stale", "Stale$\\downarrow$")]
    lines = ["\\begin{tabular}{l" + "r" * (len(cols) * len(loads)) + "}", "\\toprule"]
    if loads:
        lines.append(" & " + " & ".join(f"\\multicolumn{{{len(cols)}}}{{c}}{{{ld.capitalize()} load}}"
                                        for ld in loads) + " \\\\")
        lines.append(" ".join(f"\\cmidrule(lr){{{2 + i * len(cols)}-{1 + (i + 1) * len(cols)}}}"
                              for i in range(len(loads))))
        lines.append("Condition & " + " & ".join(h for _ in loads for _, h in cols) + " \\\\")
    for m, mname in MODELS.items():
        dm = core[core.model == m] if not core.empty else core
        if dm.empty:
            continue
        lines += ["\\midrule", f"\\multicolumn{{{1 + len(cols) * len(loads)}}}{{l}}{{\\textit{{{mname}}}}} \\\\"]
        for c, cname in CONDS:
            cells = []
            for ld in loads:
                d = dm[(dm.condition == c) & (dm.load == ld)]
                # stale is defined on q_loc only; others on q_loc + q_done
                for col, _ in cols:
                    mean = bootstrap_mean(d, col)[0]
                    cells.append(pct(mean))
                    macro(f"{col.replace('_', '').capitalize()}{MACRO_COND[c]}{ld.capitalize()}{MACRO_MODEL[m]}",
                          pct(mean))
            lines.append(f"{cname} & " + " & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    (out / "tab_probes.tex").write_text("\n".join(lines) + "\n")

    # rubric-free family gold: accuracy per condition x load (macro FamOursHighQwen etc.) + table
    if not core.empty and "correct_family" in core:
        fl = ["\\begin{tabular}{l" + "r" * (len(loads) * len(MODELS)) + "}", "\\toprule",
              " & " + " & ".join(f"\\multicolumn{{{len(loads)}}}{{c}}{{{n}}}" for n in MODELS.values()) + " \\\\",
              "Condition & " + " & ".join(ld for _ in MODELS for ld in loads) + " \\\\", "\\midrule"]
        for c, cname in CONDS:
            cells = []
            for m in MODELS:
                for ld in loads:
                    d = core[(core.model == m) & (core.condition == c) & (core.load == ld)]
                    mean = bootstrap_mean(d, "correct_family")[0]
                    cells.append(pct(mean))
                    macro(f"Fam{MACRO_COND[c]}{ld.capitalize()}{MACRO_MODEL[m]}", pct(mean))
            fl.append(f"{cname} & " + " & ".join(cells) + " \\\\")
        fl += ["\\bottomrule", "\\end{tabular}"]
        (out / "tab_family.tex").write_text("\n".join(fl) + "\n")
        for m in MODELS:
            for ld in loads:
                d = core[(core.model == m) & (core.load == ld)]
                diff, lo, hi = paired_diff(d, "correct_family", "ours", "raw_history")
                macro(f"FamDiff{ld.capitalize()}{MACRO_MODEL[m]}", f"{pct(diff)} [{pct(lo)}, {pct(hi)}]")

    # matched contrasts: location-probe accuracy by act x observation (e.g. \LocIntentionContradictRawLowQwen)
    loc = pdf[pdf.q == "q_loc"] if not pdf.empty else pdf
    for m in MODELS:
        for ld in loads:
            for c in ("raw_history", "speech_act_prompt", "evu_prompt", "ours"):
                d = loc[(loc.model == m) & (loc.load == ld) & (loc.condition == c)]
                for (act, obs), g in d.groupby(["act", "obs"]):
                    macro(f"Loc{act.capitalize()}{obs.capitalize()}{MACRO_COND[c]}{ld.capitalize()}{MACRO_MODEL[m]}",
                          pct(g.correct.mean()))

    # paired differences (ours vs raw) for the text
    for m in MODELS:
        for ld in loads:
            d = core[(core.model == m) & (core.load == ld)]
            for col in ("plan_as_fact", "unsupported", "correct"):
                diff, lo, hi = paired_diff(d, col, "ours", "raw_history")
                key = f"Diff{col.replace('_', '').capitalize()}{ld.capitalize()}{MACRO_MODEL[m]}"
                macro(key, f"{pct(diff)} [{pct(lo)}, {pct(hi)}]")

    # ---------------- wording robustness: plan-type acts, high load, terse families 0/1 on test bases
    if not wdf.empty:
        wl = ["\\begin{tabular}{l" + "r" * (2 * len(MODELS)) + "}", "\\toprule",
              " & " + " & ".join(f"\\multicolumn{{2}}{{c}}{{{n}}}" for n in MODELS.values()) + " \\\\",
              "Condition & " + " & ".join("PaF$\\downarrow$ & Unsup.$\\downarrow$" for _ in MODELS) + " \\\\",
              "\\midrule"]
        wcore = wdf[wdf.q.isin(["q_loc", "q_done"])]
        for c, cname in CONDS:
            cells = []
            for m in MODELS:
                d = wcore[(wcore.model == m) & (wcore.condition == c)]
                for col in ("plan_as_fact", "unsupported"):
                    mean = bootstrap_mean(d, col)[0]
                    cells.append(pct(mean))
                    macro(f"W{col.replace('_', '').capitalize()}{MACRO_COND[c]}{MACRO_MODEL[m]}", pct(mean))
            wl.append(f"{cname} & " + " & ".join(cells) + " \\\\")
        wl += ["\\bottomrule", "\\end{tabular}"]
        (out / "tab_wording.tex").write_text("\n".join(wl) + "\n")
        for m in MODELS:
            d = wcore[wcore.model == m]
            diff, lo, hi = paired_diff(d, "plan_as_fact", "ours", "raw_history")
            macro(f"WDiffPlanasfact{MACRO_MODEL[m]}", f"{pct(diff)} [{pct(lo)}, {pct(hi)}]")
    # per-family plan-as-fact (all main-set items, prompting baselines) for the wording finding
    base5 = ["raw_history", "speech_act_prompt", "tagged_memory", "evu_prompt", "coop_rules_prompt"]
    allp = pd.concat([pdf, wdf]) if not wdf.empty else pdf
    if not allp.empty:
        d = allp[(allp.act == "intention") & (allp.load == "high") & allp.condition.isin(base5)]
        for m in MODELS:
            for fam, g in d[d.model == m].groupby("fam"):
                macro(f"PafFam{['Zero', 'One', 'Two', 'Three'][int(fam)]}{MACRO_MODEL[m]}", pct(g.plan_as_fact.mean()))

    # ---------------- rollout table
    rcols = [("success", "Succ.$\\uparrow$", True), ("false_done", "False done$\\downarrow$", True),
             ("timeout", "Timeout", True), ("verification_actions", "Verify", False),
             ("questions_asked", "Ask", False), ("steps", "Steps", False)]
    rl = ["\\begin{tabular}{l" + "r" * len(rcols) + "}", "\\toprule",
          "Condition & " + " & ".join(h for _, h, _ in rcols) + " \\\\"]
    for m, mname in MODELS.items():
        dm = rdf[rdf.model == m] if not rdf.empty else rdf
        if dm.empty:
            continue
        rl += ["\\midrule", f"\\multicolumn{{{1 + len(rcols)}}}{{l}}{{\\textit{{{mname}}}}} \\\\"]
        for c, cname in CONDS:
            d = dm[dm.condition == c]
            cells = []
            for col, _, is_pct in rcols:
                mean = bootstrap_mean(d, col)[0]
                cells.append(pct(mean) if is_pct else ("--" if np.isnan(mean) else f"{mean:.2f}"))
                macro(f"R{col.replace('_', '').capitalize()}{MACRO_COND[c]}{MACRO_MODEL[m]}",
                      pct(mean) if is_pct else f"{mean:.2f}")
            rl.append(f"{cname} & " + " & ".join(cells) + " \\\\")
    rl += ["\\bottomrule", "\\end{tabular}"]
    (out / "tab_rollouts.tex").write_text("\n".join(rl) + "\n")
    for m in MODELS:
        d = rdf[rdf.model == m] if not rdf.empty else rdf
        for col in ("success", "false_done"):
            diff, lo, hi = paired_diff(d, col, "ours", "raw_history") if not d.empty else (np.nan,) * 3
            macro(f"RDiff{col.replace('_', '').capitalize()}{MACRO_MODEL[m]}", f"{pct(diff)} [{pct(lo)}, {pct(hi)}]")

    # ---------------- parser table
    pl = ["\\begin{tabular}{lrrrr}", "\\toprule", "Model & Act type & Object & Location & Correction link \\\\",
          "\\midrule"]
    if not pf.empty:
        pf = pf[pf.variant.isin(set(pdf.variant))] if not pdf.empty else pf
        for m, mname in MODELS.items():
            d = pf[pf.model == m]
            if d.empty:
                continue
            vals = [d[c].mean() for c in ("act_ok", "obj_ok", "loc_ok", "corr_ok")]
            pl.append(f"{mname} & " + " & ".join(pct(v) for v in vals) + " \\\\")
            macro(f"ParserAct{MACRO_MODEL[m]}", pct(vals[0]))
    pl += ["\\bottomrule", "\\end{tabular}"]
    (out / "tab_parser.tex").write_text("\n".join(pl) + "\n")

    # counts
    if not pdf.empty:
        macro("NVariantsTest", str(pdf.variant.str.removesuffix("-hi").nunique()))
        macro("NBasesTest", str(pdf.base.nunique()))
    if not rdf.empty:
        macro("NRolloutsPerCond", str(int(rdf.groupby(["model", "condition"]).size().min())))
    (out / "macros.tex").write_text("\n".join(sorted(set(macros))) + "\n")
    print(f"wrote {out}/tab_probes.tex, tab_rollouts.tex, tab_parser.tex, macros.tex ({len(macros)} macros)")


if __name__ == "__main__":
    main()
