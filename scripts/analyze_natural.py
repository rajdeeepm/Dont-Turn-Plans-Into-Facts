"""Natural-language test set + learned tracker (end to end).

Natural set: the same test variants as the main grid, with every partner message rewritten by a different
model family (Mistral-Small-3.2; scripts/paraphrase_natural.py), meaning pinned to the gold record. Variant
ids are shared with the template set, so family gold and pairing carry over.

Inputs (copied from the DL box), per model:
  outputs/<m>/{probes,probes_high,rollouts,rollouts_high}_natural.jsonl   (baselines, ours, ours_learned)
  outputs/<m>/{probes,probes_high,rollouts,rollouts_high}_learned.jsonl   (ours_learned on the template set)
  outputs/<m>/{probes,probes_high,rollouts}.jsonl                         (main grid, for template-set ours)

    python scripts/analyze_natural.py   # -> paper/acl/generated/tab_natural.tex, natural_macros.tex
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from p2f.eval.metrics import bootstrap_mean, load_results, paired_diff, probe_frame, rollout_frame
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import Variant

ROOT = Path(__file__).resolve().parents[1]
OUT, GEN, DATA = ROOT / "outputs", ROOT / "paper/acl/generated", ROOT / "data/scenarios"
MODELS = {"qwen35_9b": ("Qwen3.5-9B", "Qwen"), "gemma4_12b": ("Gemma-4-12B", "Gemma")}
CONDS = [("raw_history", "Raw history", "Raw"), ("speech_act_prompt", "Speech-act prompt", "Sap"),
         ("evu_prompt", "EVU prompt", "Evu"), ("simtom_prompt", "SimToM", "Simtom"),
         ("ours", "\\textbf{Ours} (parser + rules)", "Ours"), ("ours_notype", "\\quad $-$ act types", "NoType"),
         ("ours_learned", "\\quad learned tracker", "Learned")]


def pct(x: float) -> str:
    return "--" if x is None or np.isnan(x) else f"{100 * x:.1f}"


def ci(t: tuple[float, float, float]) -> str:
    return "--" if np.isnan(t[0]) else f"{100 * t[0]:+.1f} [{100 * t[1]:+.1f}, {100 * t[2]:+.1f}]"


def frames(m: str, files: list[str], variants: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    probes, rolls = [], []
    for f in files:
        p = OUT / m / f"{f}.jsonl"
        if p.exists():
            (probes if f.startswith("probes") else rolls).extend(load_results(p))
    pdf = probe_frame(probes, variants) if probes else pd.DataFrame()
    rdf = rollout_frame(rolls, variants) if rolls else pd.DataFrame()
    if not pdf.empty:
        pdf = pdf[(pdf.split == "test") & pdf.q.isin(["q_loc", "q_done"])]
    if not rdf.empty:
        rdf = rdf[rdf.split == "test"]
    return pdf, rdf


def main() -> None:
    variants = {v.id: v for f in ("variants_natural.jsonl", "variants_natural_high.jsonl")
                for v in load_jsonl(DATA / f, Variant)}
    tvariants = {v.id: v for f in ("variants.jsonl", "variants_high.jsonl") for v in load_jsonl(DATA / f, Variant)}
    mac: dict[str, str] = {}
    cols = ["PaF low$\\downarrow$", "PaF high$\\downarrow$", "Fam.\\ acc.$\\uparrow$", "Succ.$\\uparrow$"]
    lines = ["\\begin{tabular}{l" + "r" * (len(cols) * len(MODELS)) + "}", "\\toprule",
             " & " + " & ".join(f"\\multicolumn{{{len(cols)}}}{{c}}{{{n}}}" for n, _ in MODELS.values()) + " \\\\",
             "Condition & " + " & ".join(cols * len(MODELS)) + " \\\\", "\\midrule"]
    rows = {c: [] for c, _, _ in CONDS}
    for m, (_, mt) in MODELS.items():
        nat = [f"{k}{s}_natural" for k in ("probes", "rollouts") for s in ("", "_high")]
        pdf, rdf = frames(m, nat, variants)
        for c, _, ct in CONDS:
            cells = []
            for ld in ("low", "high"):
                d = pdf[(pdf.condition == c) & (pdf.load == ld)] if not pdf.empty else pdf
                v = bootstrap_mean(d, "plan_as_fact")[0] if not d.empty else np.nan
                cells.append(pct(v))
                mac[f"NatPaf{ct}{ld.capitalize()}{mt}"] = pct(v)
            d = pdf[pdf.condition == c] if not pdf.empty else pdf
            v = bootstrap_mean(d, "correct_family")[0] if not d.empty else np.nan
            cells.append(pct(v))
            mac[f"NatFam{ct}{mt}"] = pct(v)
            d = rdf[rdf.condition == c] if not rdf.empty else rdf
            v = bootstrap_mean(d, "success")[0] if not d.empty else np.nan
            cells.append(pct(v))
            mac[f"NatSucc{ct}{mt}"] = pct(v)
            rows[c] += cells
        # paired contrasts on the natural set
        for a, b, name in (("ours", "raw_history", "OursRaw"), ("ours_learned", "raw_history", "LearnedRaw"),
                           ("ours_learned", "ours", "LearnedOurs"), ("ours", "simtom_prompt", "OursSimtom")):
            if not pdf.empty:
                mac[f"NatDiffFam{name}{mt}"] = ci(paired_diff(pdf, "correct_family", a, b))
                mac[f"NatDiffPaf{name}{mt}"] = ci(paired_diff(pdf, "plan_as_fact", a, b))
            if not rdf.empty:
                mac[f"NatDiffSucc{name}{mt}"] = ci(paired_diff(rdf, "success", a, b))
        # learned tracker on the TEMPLATE test set vs. ours from the main grid (same variants)
        tp, tr = frames(m, ["probes", "probes_high", "rollouts", "rollouts_high",
                            "probes_learned", "probes_high_learned", "rollouts_learned", "rollouts_high_learned"],
                        tvariants)
        if not tp.empty and "ours_learned" in set(tp.condition):
            tp = tp[tp.vset == "main"]
            for c, ct in (("ours", "Ours"), ("ours_learned", "Learned"), ("raw_history", "Raw")):
                mac[f"TplFam{ct}{mt}"] = pct(bootstrap_mean(tp[tp.condition == c], "correct_family")[0])
                mac[f"TplPafHigh{ct}{mt}"] = pct(bootstrap_mean(tp[(tp.condition == c) & (tp.load == "high")],
                                                                "plan_as_fact")[0])
            mac[f"TplDiffFamLearnedOurs{mt}"] = ci(paired_diff(tp, "correct_family", "ours_learned", "ours"))
        if not tr.empty and "ours_learned" in set(tr.condition):
            for c, ct in (("ours", "Ours"), ("ours_learned", "Learned"), ("raw_history", "Raw")):
                mac[f"TplSucc{ct}{mt}"] = pct(bootstrap_mean(tr[tr.condition == c], "success")[0])
            mac[f"TplDiffSuccLearnedOurs{mt}"] = ci(paired_diff(tr, "success", "ours_learned", "ours"))
    for c, cname, _ in CONDS:
        lines.append(f"{cname} & " + " & ".join(rows[c]) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    GEN.mkdir(parents=True, exist_ok=True)
    (GEN / "tab_natural.tex").write_text("\n".join(lines) + "\n")
    (GEN / "natural_macros.tex").write_text("".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in sorted(mac.items())))
    print("\n".join(lines))
    for k, v in sorted(mac.items()):
        if "Diff" in k or k.startswith("Tpl"):
            print(k, v)


if __name__ == "__main__":
    main()
