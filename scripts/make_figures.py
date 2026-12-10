"""Figures for the report and slides (static, light mode).

    python scripts/make_figures.py --models qwen35_9b,gemma4_12b --split test --out paper/acl/figures

Encoding is consistent across figures: each model keeps one categorical color everywhere
(slot 1 blue, slot 2 orange of the validated reference palette). Error bars are 95% bootstrap
CIs over base scenarios.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from p2f.eval.metrics import bootstrap_mean, load_results, probe_frame, rollout_frame  # noqa: E402
from p2f.scenarios.expand import load_jsonl  # noqa: E402
from p2f.scenarios.schema import Variant  # noqa: E402

SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
MODEL_COLOR = {"qwen35_9b": "#2a78d6", "gemma4_12b": "#eb6834", "llama8b": "#1baf7a"}
MODEL_LABEL = {"qwen35_9b": "Qwen3.5-9B", "gemma4_12b": "Gemma-4-12B", "llama8b": "Llama-3.1-8B"}
COND_LABEL = {
    "raw_history": "Raw history", "speech_act_prompt": "Speech-act prompt", "tagged_memory": "Tagged memory",
    "evu_prompt": "EVU prompt", "coop_rules_prompt": "Coop. rules", "simtom_prompt": "SimToM", "ours": "Ours",
    "ours_notype": "Ours − act types", "ours_gold": "Ours + gold acts",
}
ORDER = list(COND_LABEL)


def style() -> None:
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "font.family": "serif", "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
        "xtick.color": INK2, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "legend.frameon": False, "legend.fontsize": 8,
    })


def save(fig, out: Path, name: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(out / f"{name}.{ext}", dpi=220, bbox_inches="tight")
    plt.close(fig)
    print("wrote", out / f"{name}.pdf")


def dot_plot(df: pd.DataFrame, col: str, models: list[str], title: str, xlabel: str, out: Path, name: str,
             filt=None, pct=True) -> None:
    """Horizontal dot plot: conditions on y, one colored series per model, CI whiskers."""
    conds = [c for c in ORDER if c in set(df.condition)]
    fig, ax = plt.subplots(figsize=(3.3, 0.32 * len(conds) + 0.8))
    offs = np.linspace(-0.15, 0.15, len(models)) if len(models) > 1 else [0.0]
    k = 100 if pct else 1
    for m, off in zip(models, offs):
        d = df[df.model == m]
        if filt is not None:
            d = filt(d)
        for i, c in enumerate(conds):
            mean, lo, hi = bootstrap_mean(d[d.condition == c], col)
            if np.isnan(mean):
                continue
            y = i + off
            ax.plot([lo * k, hi * k], [y, y], color=MODEL_COLOR[m], lw=1.2, solid_capstyle="round")
            ax.plot(mean * k, y, "o", ms=5, color=MODEL_COLOR[m], mec=SURFACE, mew=1.2,
                    label=MODEL_LABEL[m] if i == 0 else None)
    ax.set_yticks(range(len(conds)), [COND_LABEL[c] for c in conds])
    for t, c in zip(ax.get_yticklabels(), conds):
        if c == "ours":
            t.set_fontweight("bold")
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel(xlabel)
    ax.set_title(title, loc="left", fontsize=9, color=INK)
    ax.set_xlim(left=0)
    if len(models) > 1:
        ax.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.22), ncol=len(models), handletextpad=0.2,
                  columnspacing=1.2)
    save(fig, out, name)


def load_slopes(df: pd.DataFrame, col: str, models: list[str], title: str, out: Path, name: str) -> None:
    """Small multiples per condition: error rate at low vs high load, one line per model."""
    conds = [c for c in ORDER if c in set(df.condition)]
    fig, axes = plt.subplots(1, len(conds), figsize=(6.8, 1.9), sharey=True)
    ymax = 0
    for ax, c in zip(np.atleast_1d(axes), conds):
        for m in models:
            ys, los, his = [], [], []
            for load in ("low", "high"):
                mean, lo, hi = bootstrap_mean(df[(df.model == m) & (df.condition == c) & (df.load == load)], col)
                ys.append(mean * 100)
                los.append(lo * 100)
                his.append(hi * 100)
            ax.plot([0, 1], ys, "-o", color=MODEL_COLOR[m], lw=2, ms=4, mec=SURFACE, mew=1,
                    label=MODEL_LABEL[m])
            ax.vlines([0, 1], los, his, color=MODEL_COLOR[m], lw=0.8, alpha=0.6)
            ymax = max(ymax, np.nanmax(his))
        ax.set_xticks([0, 1], ["low", "high"])
        ax.set_xlim(-0.3, 1.3)
        ax.set_title(COND_LABEL[c], fontsize=7.5, color=INK, fontweight="bold" if c == "ours" else "normal")
        ax.grid(axis="x", visible=False)
    np.atleast_1d(axes)[0].set_ylabel("% of probes")
    np.atleast_1d(axes)[0].set_ylim(0, max(5, ymax * 1.1))
    np.atleast_1d(axes)[-1].legend(loc="upper right", fontsize=7)
    fig.suptitle(title, x=0.01, ha="left", fontsize=9, color=INK)
    fig.tight_layout()
    save(fig, out, name)


def act_obs_table(df: pd.DataFrame, model: str, conds: list[str], out: Path, name: str) -> None:
    """Heatmap (single blue sequential ramp) of q_loc accuracy by speech act x observation."""
    d = df[(df.model == model) & (df.q == "q_loc")]
    acts = ["report", "intention", "prediction", "request", "inference", "correction"]
    obs = ["none", "confirm", "contradict"]
    fig, axes = plt.subplots(1, len(conds), figsize=(2.3 * len(conds), 2.3), sharey=True)
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list(
        "blue", ["#cde2fb", "#86b6ef", "#3987e5", "#256abf", "#104281"])
    for ax, c in zip(np.atleast_1d(axes), conds):
        g = d[d.condition == c].pivot_table(index="act", columns="obs", values="correct", aggfunc="mean")
        g = g.reindex(index=acts, columns=obs) * 100
        ax.imshow(g.to_numpy(dtype=float), cmap=cmap, vmin=0, vmax=100, aspect="auto")
        for i in range(len(acts)):
            for j in range(len(obs)):
                v = g.iloc[i, j]
                if not np.isnan(v):
                    ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7,
                            color="#ffffff" if v > 60 else INK)
        ax.set_xticks(range(len(obs)), obs, fontsize=7)
        ax.set_yticks(range(len(acts)), acts, fontsize=7)
        ax.set_title(COND_LABEL[c], fontsize=8, color=INK)
        ax.grid(False)
        for s in ax.spines.values():
            s.set_visible(False)
    fig.suptitle(f"Location-probe accuracy (%), {MODEL_LABEL[model]}: speech act x own observation",
                 x=0.01, ha="left", fontsize=9, color=INK)
    fig.tight_layout()
    save(fig, out, name)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="qwen35_9b,gemma4_12b")
    ap.add_argument("--split", default="test")
    ap.add_argument("--results", default="outputs")
    ap.add_argument("--data", default="data/scenarios")
    ap.add_argument("--out", default="paper/acl/figures")
    args = ap.parse_args()
    style()
    out = Path(args.out)
    models = args.models.split(",")
    variants = {v.id: v for f in ("variants.jsonl", "variants_high.jsonl", "variants_wording.jsonl") if (Path(args.data) / f).exists()
                for v in load_jsonl(Path(args.data) / f, Variant)}
    probes, rolls = [], []
    for m in models:
        for suffix in ("", "_high", "_wording"):
            for kind, acc in (("probes", probes), ("rollouts", rolls)):
                p = Path(args.results) / m / f"{kind}{suffix}.jsonl"
                if p.exists():
                    acc += load_results(p)
    pdf = probe_frame(probes, variants)
    rdf = rollout_frame(rolls, variants)
    if args.split != "all":
        pdf = pdf[pdf.split == args.split] if not pdf.empty else pdf
        rdf = rdf[rdf.split == args.split] if not rdf.empty else rdf
    wdf = pdf[pdf.vset == "wording"] if not pdf.empty else pdf
    pdf = pdf[pdf.vset == "main"] if not pdf.empty else pdf
    rdf = rdf[rdf.vset == "main"] if not rdf.empty else rdf

    if not pdf.empty:
        dot_plot(pdf[pdf.q.isin(["q_loc", "q_done"])], "unsupported", models,
                 "Unwarranted belief updates (lower is better)", "% of location/completion probes",
                 out, "fig_unsupported", filt=lambda d: d[d.load == "low"] if "load" in d else d)
        dot_plot(pdf, "stale", models, "Stale beliefs after correction or contradiction",
                 "% answering 'yes'", out, "fig_stale")
        dot_plot(pdf[pdf.q.isin(["q_loc", "q_done"])], "correct", models, "Belief-probe accuracy (higher is better)",
                 "% correct", out, "fig_correct")
        if "high" in set(pdf.load):
            load_slopes(pdf[pdf.q.isin(["q_loc", "q_done"])], "unsupported", models,
                        "Unwarranted updates as coordination load grows", out, "fig_load")
            load_slopes(pdf[pdf.q.isin(["q_loc", "q_done"])].assign(err=lambda d: 1 - d.correct), "err", models,
                        "Belief-probe errors as coordination load grows", out, "fig_load_err")
        for m in models:
            act_obs_table(pdf, m, ["raw_history", "ours"], out, f"fig_act_obs_{m}")
    if not wdf.empty:
        dot_plot(wdf[wdf.q.isin(["q_loc", "q_done"])], "plan_as_fact", models,
                 "Plan-as-fact with terse wording under load (unseen scenarios)", "% of plan-type probes",
                 out, "fig_wording")
    if not rdf.empty:
        dot_plot(rdf, "success", models, "Task success within budget (higher is better)", "% of episodes",
                 out, "fig_rollout_success")
        dot_plot(rdf, "false_done", models, "Premature 'done' declarations (lower is better)", "% of episodes",
                 out, "fig_false_done")


if __name__ == "__main__":
    main()
