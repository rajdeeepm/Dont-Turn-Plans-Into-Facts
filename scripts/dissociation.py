"""Same-model dissociation: does a model that RECOGNIZES a plan as a plan still TREAT it as a fact?

Every item is a scenario whose partner message is a plan (intention / prediction / request) and in which the
recipient has made no relevant observation, so any "yes" to "is the object there?" / "is the task done?" is a
plan-as-fact error. For each model we join, on the same variant:

  recognition  the model's own parse of that message in the `ours` run (it is the parser there): act type correct
  belief       the same model's answers in a baseline condition (raw history; speech-act prompt, which tells it the
               act types): plan_as_fact per probe question

and report P(plan-as-fact | recognized), P(plan-as-fact | not recognized) and the share of all plan-as-fact
errors made on items the model recognized. The share must be read next to its base rate (most items are recognized), so compare the two rates.
Bootstrap CIs resample base scenarios.

    python scripts/dissociation.py      # -> paper/acl/generated/{tab_dissociation.tex, dissociation.csv, dissociation_macros.tex}
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from p2f.eval.metrics import PLAN_ACTS, probe_frame
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import Variant

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "paper/acl/generated"
BASELINES = ["raw_history", "speech_act_prompt"]
# (output file stem, variant files): the 640-variant panel subset and the main / high-load test sets; the LLM
# paraphrased ("natural") wording is kept separate
SETS = {
    "panel": ("probes_panel", ["variants_panel.jsonl"]),
    "main": ("probes", ["variants.jsonl"]),
    "high": ("probes_high", ["variants_high.jsonl"]),
    "natural": ("probes_natural", ["variants_natural.jsonl"]),
    "natural_high": ("probes_high_natural", ["variants_natural_high.jsonl"]),
}


def short_of(run: str) -> str:
    return re.sub(r"(-think|-free|-s\d+)+$", "", run)


def recognized(rows: list[dict], V: dict) -> dict[str, bool]:
    """variant -> did the model type every plan-act message of that variant correctly (from its `ours` run)."""
    out = {}
    for r in rows:
        if r["condition"] != "ours" or r["variant"] not in V:
            continue
        gold = V[r["variant"]].gold_records
        parsed = r.get("parsed") or []
        idx = [i for i, g in enumerate(gold) if g.act_type in PLAN_ACTS]
        if not idx or len(parsed) < len(gold):
            continue
        # a parse with neither object nor location is the parser's fallback after unusable output (e.g. gpt-oss
        # reasoning text), not a recognition decision: leave the item out rather than count it as misrecognized
        if any(parsed[i].get("object") is None and parsed[i].get("location") is None for i in idx):
            continue
        out[r["variant"]] = all(parsed[i].get("act_type") == gold[i].act_type for i in idx)
    return out


def boot_rate(d: pd.DataFrame, col: str, n: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    if d.empty:
        return (np.nan, np.nan, np.nan)
    g = d.groupby("base")[col].agg(["sum", "count"])
    s, c = g["sum"].to_numpy(), g["count"].to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(s), (n, len(s)))
    b = s[idx].sum(1) / np.maximum(c[idx].sum(1), 1)
    return float(s.sum() / c.sum()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def load() -> pd.DataFrame:
    frames = []
    for name, (stem, vfiles) in SETS.items():
        V = {v.id: v for f in vfiles for v in load_jsonl(ROOT / "data/scenarios" / f, Variant)}
        for f in sorted(ROOT.glob(f"outputs/*/{stem}.jsonl")):
            rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
            rows = [r for r in rows if r["variant"] in V]
            rec = recognized(rows, V)
            base = [r for r in rows if r["condition"] in BASELINES]
            if not rec or not base:
                continue
            df = probe_frame(base, V)
            df = df[df.plan_as_fact.notna() & (df.split == "test")].copy()  # never dev items
            df["recognized"] = df.variant.map(rec)
            df = df[df.recognized.notna()]
            df["set"], df["run"], df["short"] = name, f.parent.name, short_of(f.parent.name)
            frames.append(df)
    return pd.concat(frames, ignore_index=True)


def main() -> None:
    df = load()
    rows = []
    for (s, run, cond), d in df.groupby(["set", "run", "condition"]):
        rec, unrec = d[d.recognized == True], d[d.recognized == False]  # noqa: E712
        errs = d[d.plan_as_fact == 1]
        rows.append(dict(set=s, run=run, condition=cond, n=len(d), recog_rate=d.recognized.mean(),
                         paf=d.plan_as_fact.mean(),
                         paf_given_recog=rec.plan_as_fact.mean() if len(rec) else np.nan,
                         paf_given_unrecog=unrec.plan_as_fact.mean() if len(unrec) else np.nan,
                         n_unrecog=len(unrec), n_err=len(errs),
                         share_err_recog=errs.recognized.mean() if len(errs) else np.nan))
    t = pd.DataFrame(rows)
    GEN.mkdir(parents=True, exist_ok=True)
    t.to_csv(GEN / "dissociation.csv", index=False)

    # pooled over all runs: errors made on recognized items, with a base-scenario bootstrap
    mac, lines = {}, []
    for cond in BASELINES:
        d = df[df.condition == cond]
        err = d[d.plan_as_fact == 1].copy()
        err["on_recog"] = err.recognized.astype(float)
        share = boot_rate(err, "on_recog")
        rec = boot_rate(d[d.recognized == True], "plan_as_fact")  # noqa: E712
        key = "Raw" if cond == "raw_history" else "Prompt"
        mac[f"Dis{key}Share"] = f"{100 * share[0]:.1f}"
        mac[f"Dis{key}ShareLo"], mac[f"Dis{key}ShareHi"] = f"{100 * share[1]:.1f}", f"{100 * share[2]:.1f}"
        mac[f"Dis{key}PafRecog"] = f"{100 * rec[0]:.1f}"
        mac[f"Dis{key}NErr"] = str(len(err))
        print(f"{cond}: {len(err)} plan-as-fact errors over {d.run.nunique()} runs; "
              f"{100 * share[0]:.1f}% [{100 * share[1]:.1f}, {100 * share[2]:.1f}] on items the same model typed "
              f"correctly; P(plan-as-fact | recognized) = {100 * rec[0]:.1f}% [{100 * rec[1]:.1f}, {100 * rec[2]:.1f}]")
    # the share above is only meaningful next to its base rate: most items are recognized, so most errors fall there
    raw = df[df.condition == "raw_history"]
    mac["DisBaseRecog"] = f"{100 * raw.recognized.astype(bool).mean():.1f}"
    mac["DisPafUnrecog"] = f"{100 * raw[raw.recognized == False].plan_as_fact.mean():.1f}"  # noqa: E712
    for st, k in (("main", "Low"), ("high", "High")):
        q = raw[(raw.set == st) & (raw.run == "qwen35_9b")]
        mac[f"DisQwenLoad{k}"] = f"{100 * q.plan_as_fact.mean():.1f}"
    mac["DisRecogRate"] = f"{100 * df.drop_duplicates(['run', 'set', 'variant']).recognized.mean():.1f}"

    # per-model table on the panel set, raw history
    p = t[(t.set == "panel") & (t.condition == "raw_history")].copy()
    p["short"] = p.run.map(short_of)
    p = p.sort_values("paf", ascending=False)
    lines += ["\\begin{tabular}{lrrrrr}", "\\toprule",
              "Model & recog. & PaF & PaF$\\mid$recog. & PaF$\\mid$not & errors on recog. \\\\", "\\midrule"]
    pct = lambda x: "--" if pd.isna(x) else f"{100 * x:.1f}"  # noqa: E731
    for _, r in p.iterrows():
        lines.append(f"{r.run} & {pct(r.recog_rate)} & {pct(r.paf)} & {pct(r.paf_given_recog)} & "
                     f"{pct(r.paf_given_unrecog)} ({r.n_unrecog}) & {pct(r.share_err_recog)} ({r.n_err}) \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    (GEN / "tab_dissociation.tex").write_text("\n".join(lines).replace("_", "\\_") + "\n")
    (GEN / "dissociation_macros.tex").write_text("".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in sorted(mac.items())))
    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print(p[["run", "n", "recog_rate", "paf", "paf_given_recog", "paf_given_unrecog", "n_unrecog", "n_err",
                 "share_err_recog"]].round(3).to_string(index=False))
        print(t[t.set != "panel"].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
