"""Generality panel: the same 640-variant test subset across open-weight models.

    python scripts/analyze_panel.py            # -> paper/generated/tab_panel.tex, panel.csv, panel_macros.tex

Per model and condition: probe error (1 - correct), plan-as-fact rate, unsupported-update rate and
stale-belief rate; paired differences vs raw history with a bootstrap over base scenarios.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from p2f.eval.metrics import paired_diff, probe_frame
from p2f.llm.backend import MODELS
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import Variant

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "paper/generated"
CONDS = ["raw_history", "speech_act_prompt", "evu_prompt", "ours", "ours_notype"]
BASELINES = ["raw_history", "speech_act_prompt", "evu_prompt"]

# family, display name, parameters (B, total), note
META = {
    "qwen35_0p8b": ("Qwen", "Qwen3.5-0.8B", 0.8, ""), "qwen35_2b": ("Qwen", "Qwen3.5-2B", 2, ""),
    "qwen35_4b": ("Qwen", "Qwen3.5-4B", 4, ""), "qwen35_9b": ("Qwen", "Qwen3.5-9B", 9, ""),
    "qwen35_27b": ("Qwen", "Qwen3.5-27B", 27, ""), "qwen36_27b": ("Qwen", "Qwen3.6-27B", 27, ""),
    "qwen36_35b_a3b": ("Qwen", "Qwen3.6-35B-A3B", 35, "MoE"), "qwen25_7b": ("Qwen", "Qwen2.5-7B", 7, "older"),
    "qwen3_8b": ("Qwen", "Qwen3-8B", 8, "older"), "qwen3_8b_fp8": ("Qwen", "Qwen3-8B", 8, "FP8"),
    "qwen3_8b_awq": ("Qwen", "Qwen3-8B", 8, "AWQ 4-bit"),
    "gemma4_e4b": ("Gemma", "Gemma-4-E4B", 4, ""), "gemma4_12b": ("Gemma", "Gemma-4-12B", 12, ""),
    "gemma4_12b_qat": ("Gemma", "Gemma-4-12B", 12, "QAT W4A16"),
    "gemma4_26b_a4b": ("Gemma", "Gemma-4-26B-A4B", 26, "MoE"), "gemma4_31b": ("Gemma", "Gemma-4-31B", 31, ""),
    "mistral7b_v03": ("Mistral", "Mistral-7B-v0.3", 7, "older"), "ministral8b": ("Mistral", "Ministral-8B", 8, ""),
    "mistral_small32": ("Mistral", "Mistral-Small-3.2-24B", 24, ""),
    "phi4_mini": ("Phi", "Phi-4-mini", 3.8, ""), "phi4": ("Phi", "Phi-4", 14, ""),
    "granite42_8b": ("Granite", "Granite-4.2-8B", 8, ""),
    "olmo2_7b": ("OLMo", "OLMo-2-7B", 7, "older"), "olmo2_13b": ("OLMo", "OLMo-2-13B", 13, "older"),
    "r1_qwen7b": ("DeepSeek", "R1-Distill-Qwen-7B", 7, "reasoning"), "gptoss_20b": ("OpenAI", "gpt-oss-20b", 21, "reasoning, MoE"),
    "llama31_8b": ("Llama", "Llama-3.1-8B", 8, "older"), "llama33_70b": ("Llama", "Llama-3.3-70B", 70, ""),
    "gemma3_4b": ("Gemma", "Gemma-3-4B", 4, "older"), "gemma3_12b": ("Gemma", "Gemma-3-12B", 12, "older"),
}
FAMILY_ORDER = ["Qwen", "Gemma", "Mistral", "Phi", "Granite", "OLMo", "Llama", "DeepSeek", "OpenAI"]


def short_of(run: str) -> str:
    return re.sub(r"(-think|-free|-s\d+)+$", "", run)


def load_panel() -> pd.DataFrame:
    V = {v.id: v for v in load_jsonl(ROOT / "data/scenarios/variants_panel.jsonl", Variant)}
    frames = []
    for f in sorted(ROOT.glob("outputs/*/probes_panel.jsonl")):
        rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
        if not rows:
            continue
        df = probe_frame(rows, V)
        df["run"] = f.parent.name
        df["short"] = short_of(f.parent.name)
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    df["error"] = 1 - df["correct"]
    # unverified partner report, location question: the rubric credits believing the report, our layer
    # deliberately answers "unknown" (see paper); reported separately so it cannot drive the comparison
    df["error_ex"] = df["error"].where(~((df.q == "q_loc") & (df.warrant == "reported_true")))
    df["fam_error"] = 1 - df["correct_family"]
    df["invalid"] = (df["answer"] == "invalid").astype(float)
    return df


METRICS = ("fam_error", "error_ex", "error", "plan_as_fact", "unsupported", "stale")


def main() -> None:
    df = load_panel()
    out = []
    for run, d in df.groupby("run"):
        short = short_of(run)
        fam, name, size, note = META.get(short, ("?", short, np.nan, ""))
        row = {"run": run, "short": short, "family": fam, "name": name, "size": size, "note": note,
               "grammar": not run.endswith("-free") and "-think" not in run,
               "invalid": d.invalid.mean(), "n_probe_items": int((d.condition == "raw_history").sum())}
        for c in CONDS:
            dc = d[d.condition == c]
            for m in METRICS:
                row[f"{c}_{m}"] = dc[m].mean() if len(dc) else np.nan
        for m in METRICS[:4]:
            for c in BASELINES + ["ours_notype"]:
                mu, lo, hi = paired_diff(d, m, "ours", c)
                row[f"d_{m}_{c}"], row[f"d_{m}_{c}_lo"], row[f"d_{m}_{c}_hi"] = mu, lo, hi
        out.append(row)
    t = pd.DataFrame(out)
    # one run per model: prefer the grammar run where both exist; drop format failures (>50% invalid)
    t = t.sort_values("grammar", ascending=False).drop_duplicates("short")
    failed = t[t.invalid > 0.5]
    t = t[t.invalid <= 0.5].copy()
    t["fam_rank"] = t.family.map({f: i for i, f in enumerate(FAMILY_ORDER)}).fillna(99)
    t = t.sort_values(["fam_rank", "size", "note"]).drop(columns="fam_rank")
    GEN.mkdir(parents=True, exist_ok=True)
    t.to_csv(GEN / "panel.csv", index=False)

    pd.set_option("display.width", 250)
    show = ["name", "note"] + [f"{c}_fam_error" for c in CONDS] + ["raw_history_plan_as_fact", "ours_plan_as_fact",
                                                                    "d_error_ex_raw_history"]
    print(t[show].set_index("name").round(3).to_string())
    if len(failed):
        print("excluded (format failure):", failed.run.tolist())

    n = len(t)
    best_base = lambda m: t[[f"{c}_{m}" for c in BASELINES]].min(axis=1)
    w = {
        "PanelN": n, "PanelFamilies": t.family.nunique(),
        "PanelFamBest": int((t.ours_fam_error < best_base("fam_error")).sum()),
        "PanelFamSigRaw": int((t.d_fam_error_raw_history_hi < 0).sum()),
        "PanelFamNotype": int((t.ours_fam_error < t.ours_notype_fam_error).sum()),
        "PanelExLowerRaw": int((t.ours_error_ex < t.raw_history_error_ex).sum()),
        "PanelExSigRaw": int((t.d_error_ex_raw_history_hi < 0).sum()),
        "PanelExSigWorse": int((t.d_error_ex_raw_history_lo > 0).sum()),
        "PanelRubricLowerRaw": int((t.ours_error < t.raw_history_error).sum()),
        "PanelPafLower": int((t.ours_plan_as_fact <= t.raw_history_plan_as_fact).sum()),
        "PanelPafZero": int((t.ours_plan_as_fact < 0.005).sum()),
        "PanelPafSig": int((t.d_plan_as_fact_raw_history_hi < 0).sum()),
    }
    for m, k in (("fam_error", "Fam"), ("error_ex", "Ex"), ("plan_as_fact", "Paf")):
        for c, kc in (("raw_history", "Raw"), ("ours", "Ours")):
            w[f"PanelMean{kc}{k}"] = f"{100 * t[f'{c}_{m}'].mean():.1f}"
    print("\n" + "  ".join(f"{k}={v}" for k, v in w.items()))

    def pct(x):
        return "--" if pd.isna(x) else f"{100 * x:.1f}"

    def dci(r, m, c):
        mu, lo, hi = r[f"d_{m}_{c}"], r[f"d_{m}_{c}_lo"], r[f"d_{m}_{c}_hi"]
        if pd.isna(mu):
            return "--"
        s = f"{100 * mu:+.1f}"
        return f"\\textbf{{{s}}}" if hi < 0 else (f"{s}$^\\dagger$" if lo > 0 else s)

    lines = [r"\begin{tabular}{ll rrrrr rr r}", r"\toprule",
             r" & & \multicolumn{5}{c}{Belief error, family gold (\%)} & \multicolumn{2}{c}{Plan-as-fact (\%)} & Rubric \\",
             r"\cmidrule(lr){3-7}\cmidrule(lr){8-9}\cmidrule(lr){10-10}",
             r"Model & Variant & Raw & SA & EVU & \textbf{Ours} & $-$types & Raw & \textbf{Ours} & $\Delta$ \\",
             r"\midrule"]
    last = None
    for _, r in t.iterrows():
        if last is not None and r.family != last:
            lines.append(r"\addlinespace[2pt]")
        last = r.family
        best = min(r[f"{c}_fam_error"] for c in CONDS)
        cells = [(f"\\underline{{{pct(r[f'{c}_fam_error'])}}}" if r[f"{c}_fam_error"] == best else pct(r[f"{c}_fam_error"]))
                 for c in CONDS]
        cells += [pct(r.raw_history_plan_as_fact), pct(r.ours_plan_as_fact), dci(r, "error_ex", "raw_history")]
        lines.append(f"{r['name']} & {r['note'] or '--'} & " + " & ".join(cells) + " \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (GEN / "tab_panel.tex").write_text("\n".join(lines) + "\n")
    (GEN / "panel_macros.tex").write_text("".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in w.items()))
    print("wrote", GEN / "tab_panel.tex", GEN / "panel_macros.tex", GEN / "panel.csv")


if __name__ == "__main__":
    main()
