"""Results Figure 2b: could fixing wrong beliefs explain our gain?

    python paper/scripts/results_2b_belief_ceiling.py
    -> paper/acl/figures/results/results_2b_belief_ceiling_reasoning_on.{png,pdf}   (slide figure)
       paper/acl/figures/results/results_2b_belief_ceiling_reasoning_off.{png,pdf}  (paper, RQ3)
       paper/acl/figures/results/results_2b_belief_ceiling.csv                     (all four settings)

Blue: share of plain-history failures with a wrong probed belief (Figure 2). Gray: the share that would be needed
if our layer only fixed those failures, i.e. our success gain / plain-history failure rate, with the 95% CI of the
gain (paired bootstrap over base scenarios), drawn clipped at 100%.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from paperfigs import data, style  # noqa: E402
from paperfigs.paths import FIGURES, require_outputs  # noqa: E402

OBSERVED, NEEDED = style.BLUE, style.GRAY


def table() -> pd.DataFrame:
    rows = [{"reasoning": r, "model": m, **data.belief_ceiling(m, r)} for r in ("on", "off") for m in style.MODELS]
    return pd.DataFrame(rows)


def plot(t: pd.DataFrame, name: str) -> None:
    left, ax_w, bottom, group = 1.38, 5.58, 0.75, 1.018  # inches, measured from the slide figure
    ylim = (-0.45, 1.5)
    ax_h = group * (ylim[1] - ylim[0])
    W, H = left + ax_w + 0.45, bottom + ax_h + 0.05
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([left / W, bottom / H, ax_w / W, ax_h / H])
    h, off = 0.34, 0.19
    for yv, (_, r) in zip((1, 0), t.iterrows()):
        ax.barh(yv + off, r.wrong_belief, height=h, color=OBSERVED, zorder=2)
        ax.annotate(f"{r.wrong_belief:.0f}%", (r.wrong_belief, yv + off), xytext=(4, 0), textcoords="offset points",
                    ha="left", va="center", fontsize=11, color=style.INK)
        ax.barh(yv - off, min(r.needed, 100), height=h, color=NEEDED, zorder=2)
        hi = min(r.needed_hi, 100)
        ax.plot([r.needed_lo, hi], [yv - off, yv - off], color=style.INK, lw=1.6, solid_capstyle="butt", zorder=3,
                clip_on=False)
        ax.annotate(f"{r.needed:.0f}%", (hi, yv - off), xytext=(4, 0), textcoords="offset points",
                    ha="left", va="center", fontsize=11, color=style.INK, annotation_clip=False)
    ax.set_xlim(0, 100)
    ax.set_ylim(*ylim)
    ax.grid(axis="x", color=style.GRID, lw=1.0)
    ax.spines["bottom"].set_visible(False)
    ax.set_yticks([1, 0], [style.MODEL_LABEL[m] for m in t.model], fontsize=12)
    ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"], fontsize=12)
    ax.tick_params(axis="x", pad=6)
    ax.tick_params(axis="y", pad=4.5)
    handles = [Patch(color=OBSERVED, label="Failures with a wrong belief (observed)"),
               Patch(color=NEEDED, label="Share needed to explain our gain")]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.486, -0.1), ncol=2, fontsize=10.5,
              handlelength=1.1, handleheight=0.95, columnspacing=2.0, handletextpad=0.75, borderaxespad=0)
    style.save(fig, name, FIGURES)


def main() -> None:
    require_outputs()
    style.apply()
    t = table()
    FIGURES.mkdir(parents=True, exist_ok=True)
    t.round(2).to_csv(FIGURES / "results_2b_belief_ceiling.csv", index=False)
    print(t.round(1).to_string(index=False))
    for reasoning in ("on", "off"):
        plot(t[t.reasoning == reasoning], f"results_2b_belief_ceiling_reasoning_{reasoning}")


if __name__ == "__main__":
    main()
