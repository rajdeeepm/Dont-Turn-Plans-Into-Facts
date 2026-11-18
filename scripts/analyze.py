"""Build result tables (markdown) from experiment outputs.

    python scripts/analyze.py --models llama8b,qwen7b --split test
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from p2f.eval.metrics import (fmt, load_results, paired_diff, parser_frame, probe_frame, rollout_frame,
                              summary_table)
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import Variant

ORDER = ["raw_history", "speech_act_prompt", "tagged_memory", "evu_prompt", "coop_rules_prompt", "ours",
         "ours_notype", "ours_gold"]


def _order(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    idx = sorted(df.index, key=lambda k: (k[0], k[2] if len(k) > 2 else "", ORDER.index(k[1]) if k[1] in ORDER else 99))
    return df.loc[idx]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="llama8b,qwen7b")
    ap.add_argument("--split", default="test")
    ap.add_argument("--out", default="outputs")
    ap.add_argument("--data", default="data/scenarios")
    ap.add_argument("--report", default="outputs/results.md")
    args = ap.parse_args()

    variants = {v.id: v for f in ("variants.jsonl", "variants_high.jsonl", "variants_wording.jsonl") if (Path(args.data) / f).exists()
                for v in load_jsonl(Path(args.data) / f, Variant)}
    probes, rolls = [], []
    for m in args.models.split(","):
        for suffix in ("", "_high", "_wording"):
            p = Path(args.out) / m / f"probes{suffix}.jsonl"
            r = Path(args.out) / m / f"rollouts{suffix}.jsonl"
            if p.exists():
                probes += load_results(p)
            if r.exists():
                rolls += load_results(r)
    pdf = probe_frame(probes, variants)
    rdf = rollout_frame(rolls, variants)
    if args.split != "all":
        pdf = pdf[pdf.split == args.split] if not pdf.empty else pdf
        rdf = rdf[rdf.split == args.split] if not rdf.empty else rdf

    md = [f"# Results ({args.split} split)\n", "Numbers are % with 95% bootstrap CIs over base scenarios.\n"]
    if not pdf.empty:
        md.append("## Belief probes\n")
        t = summary_table(pdf, ["correct", "unsupported", "missed", "plan_as_fact", "stale"],
                          by=("model", "condition", "load"))
        md.append(_order(t).to_markdown() + "\n")
        md.append("### q_loc accuracy by speech act\n")
        loc = pdf[pdf.q == "q_loc"]
        t2 = loc.pivot_table(index=["model", "condition"], columns="act", values="correct", aggfunc="mean") * 100
        md.append(_order(t2.round(1)).to_markdown() + "\n")
        md.append("### q_loc accuracy by speech act x observation\n")
        t3 = loc.pivot_table(index=["model", "condition"], columns=["act", "obs"], values="correct",
                             aggfunc="mean") * 100
        md.append(_order(t3.round(0)).to_markdown() + "\n")
        md.append("### Paired differences vs. raw_history (correct, q_loc + q_done)\n")
        rows = []
        core = pdf[pdf.q.isin(["q_loc", "q_done"])]
        for m in core.model.unique():
            d = core[core.model == m]
            for c in ORDER[1:]:
                rows.append(dict(model=m, condition=c, diff_correct=fmt(paired_diff(d, "correct", c, "raw_history")),
                                 diff_plan_as_fact=fmt(paired_diff(d, "plan_as_fact", c, "raw_history"))))
        md.append(pd.DataFrame(rows).to_markdown(index=False) + "\n")
        pf = parser_frame(probes, variants)
        if not pf.empty:
            md.append("### Parser accuracy (ours)\n")
            md.append((pf.groupby("model")[["act_ok", "obj_ok", "loc_ok", "corr_ok"]].mean() * 100).round(1)
                      .to_markdown() + "\n")
            md.append("Confusion (gold act x predicted act):\n")
            md.append(pd.crosstab([pf.model, pf.gold_act], pf.pred_act).to_markdown() + "\n")
    if not rdf.empty:
        md.append("## Rollouts\n")
        t = summary_table(rdf, ["success", "false_done", "timeout"], by=("model", "condition", "load"))
        md.append(_order(t).to_markdown() + "\n")
        t = summary_table(rdf, ["redundant_actions", "verification_actions", "questions_asked", "message_words",
                                "invalid_actions", "steps"], pct=False)
        md.append(_order(t).to_markdown() + "\n")
        md.append("### Success by speech act\n")
        t4 = rdf.pivot_table(index=["model", "condition"], columns="act", values="success", aggfunc="mean") * 100
        md.append(_order(t4.round(1)).to_markdown() + "\n")
        md.append("### Paired differences in success vs. raw_history\n")
        rows = []
        for m in rdf.model.unique():
            d = rdf[rdf.model == m]
            for c in ORDER[1:]:
                rows.append(dict(model=m, condition=c, diff_success=fmt(paired_diff(d, "success", c, "raw_history")),
                                 diff_false_done=fmt(paired_diff(d, "false_done", c, "raw_history"))))
        md.append(pd.DataFrame(rows).to_markdown(index=False) + "\n")

    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
