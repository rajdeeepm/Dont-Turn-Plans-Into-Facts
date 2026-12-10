"""Results Figure 3: task success minus plain history, per method, Qwen3.5-9B and Gemma-4-12B.

    python paper/scripts/results_3_success_delta.py
    -> paper/acl/figures/results/results_3a_success_delta_reasoning_off.{png,pdf,csv}
       paper/acl/figures/results/results_3b_success_delta_reasoning_on.{png,pdf,csv}

Bar: a method's success minus plain history's on the same test episodes (points). Whisker: 95% paired bootstrap
CI over the 70 test base scenarios. (a) reasoning off, one run; (b) reasoning on, two runs averaged per episode
(SimToM was not run with reasoning on).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import MultipleLocator  # noqa: E402

from paperfigs import data, style  # noqa: E402
from paperfigs.paths import FIGURES, require_outputs  # noqa: E402

# top to bottom
METHODS = [("tagged_memory", "Tagged memory"), ("simtom_prompt", "SimToM"), ("coop_rules_prompt", "Cooperation rules"),
           ("speech_act_prompt", "Speech-act prompt"), ("evu_prompt", "EVU prompt"),
           ("ours_notype_guided", "Advice, no labels"), ("ours", "Ours")]
COLOR = {"ours": style.BLUE, "ours_notype_guided": style.ORANGE}
PAD_LEFT, PAD_RIGHT = 2.5, 3.5  # x-axis room beyond the outermost CI end, for the value labels


def table(reasoning: str) -> pd.DataFrame:
    rows = []
    for model in style.MODELS:
        _, y = data.success_by_episode(model, reasoning)
        for cond, label in METHODS:
            if cond not in y:
                continue
            mu, lo, hi = data.success_delta(model, reasoning, cond)
            rows.append({"model": model, "condition": cond, "label": label, "delta": mu, "lo": lo, "hi": hi,
                         "plain_success": data.control_success(model, reasoning)})
    return pd.DataFrame(rows)


def plot(t: pd.DataFrame, name: str, ax_w: float, gap: float, label_drop: float) -> None:
    labels = [lab for c, lab in METHODS if c in set(t.condition)]
    conds = [c for c, _ in METHODS if c in set(t.condition)]
    n = len(conds)
    xlim = (t.lo.min() - PAD_LEFT, t.hi.max() + PAD_RIGHT)
    # fixed geometry in inches (measured from the slide figures): 0.364 per method row
    left, bottom, row = 1.8, 1.0, 0.364
    ax_h = row * n + 0.05
    W, H = left + 2 * ax_w + gap + 0.1, bottom + ax_h + 0.5
    fig = plt.figure(figsize=(W, H))
    axes = [fig.add_axes([(left + k * (ax_w + gap)) / W, bottom / H, ax_w / W, ax_h / H]) for k in range(2)]
    for ax, model in zip(axes, style.MODELS):
        d = t[t.model == model].set_index("condition").loc[conds]
        ys = list(range(n))[::-1]
        for yv, (cond, r) in zip(ys, d.iterrows()):
            ax.barh(yv, r.delta, height=0.62, color=COLOR.get(cond, style.GRAY), zorder=2)
            ax.plot([r.lo, r.hi], [yv, yv], color=style.INK, lw=1.6, solid_capstyle="butt", zorder=3)
            ours = cond == "ours"
            kw = dict(va="center", fontsize=10.5, color=style.INK if ours else style.MUTED,
                      fontweight="bold" if ours else "normal", textcoords="offset points")
            if r.delta >= 0:
                ax.annotate(f"{r.delta:+.1f}", (r.hi, yv), xytext=(4, 0), ha="left", **kw)
            else:
                ax.annotate(f"{r.delta:+.1f}", (r.lo, yv), xytext=(-4, 0), ha="right", **kw)
        ax.axvline(0, color=style.INK, lw=1.2, zorder=4)
        ax.grid(axis="x", color=style.GRID, lw=1.0)
        ax.set_xlim(*xlim)
        ax.xaxis.set_major_locator(MultipleLocator(5 if xlim[1] - xlim[0] > 20 else 2.5))
        ax.set_ylim(-0.6, n - 0.4)
        ax.spines["bottom"].set_visible(False)
        ax.set_title(style.MODEL_LABEL[model], loc="left", fontsize=12, fontweight="bold", pad=10)
        ax.tick_params(axis="x", labelsize=12, pad=6)
        ax.set_yticks(list(range(n))[::-1], labels if ax is axes[0] else [], fontsize=12)
    for tick, cond in zip(axes[0].get_yticklabels(), conds):
        if cond == "ours":
            tick.set_fontweight("bold")
    # centered on the saved (cropped) image
    fig.text((left + ax_w + gap / 2 - 0.83) / W, (bottom - label_drop) / H, "Task success minus plain history (points), 95% CI",
             ha="center", va="center", fontsize=11, color=style.MUTED)
    style.save(fig, name, FIGURES)


def main() -> None:
    require_outputs()
    style.apply()
    # (reasoning, output name, panel width, gap between panels, axis-label drop below the axes), inches
    for reasoning, name, ax_w, gap, drop in (("off", "results_3a_success_delta_reasoning_off", 3.72, 0.60, 0.72),
                                             ("on", "results_3b_success_delta_reasoning_on", 3.66, 0.58, 0.66)):
        t = table(reasoning)
        FIGURES.mkdir(parents=True, exist_ok=True)
        t.round(2).to_csv(FIGURES / f"{name}.csv", index=False)
        print(t.round(1).to_string(index=False))
        plot(t, name, ax_w, gap, drop)


if __name__ == "__main__":
    main()
