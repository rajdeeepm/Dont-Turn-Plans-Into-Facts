"""Results Figure 2: where plain-history failures come from.

    python paper/scripts/results_2_failure_sources.py
    -> paper/acl/figures/results/results_2_failure_sources_reasoning_on.{png,pdf,csv}   (slide figure)
       paper/acl/figures/results/results_2_failure_sources_reasoning_off.{png,pdf,csv}  (backup)

Failed plain-history rollouts, split by whether the same model answered the belief probes correctly on the same
item (probes are a separate run, so this is a correlation):
    Wrong belief                      location or completion probe wrong (rubric)
    Right belief, said done anyway    both right, B said done with the goal unmet
    Right belief, ran out of steps    both right, B used all 12 steps
Reasoning on: the two rollout runs are pooled, so n counts episode-runs (of 3,080).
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

SEGMENTS = [("wrong_belief", "Wrong belief", style.BLUE, "white"),
            ("said_done", "Right belief, said done anyway", style.ORANGE, "white"),
            ("out_of_steps", "Right belief, ran out of steps", style.LIGHT_GRAY, style.INK)]
MIN_INSIDE = 6  # segments narrower than this (in %) get their label above the bar


def table(reasoning: str) -> pd.DataFrame:
    rows = []
    for model in style.MODELS:
        counts, total = data.failure_sources(model, reasoning)
        n = sum(counts.values())
        rows.append({"model": model, "n_failures": n, "n_episode_runs": total,
                     **{k: counts[k] for k, *_ in SEGMENTS}, **{f"{k}_pct": 100 * counts[k] / n for k, *_ in SEGMENTS}})
    return pd.DataFrame(rows)


def plot(t: pd.DataFrame, name: str) -> None:
    left, ax_w, bottom, row = 1.38, 6.64, 1.0, 0.986  # inches, measured from the slide figure
    ylim = (-0.355, 1.33)
    ax_h = row * (ylim[1] - ylim[0])
    W, H = left + ax_w + 0.75, bottom + ax_h + 0.05
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([left / W, bottom / H, ax_w / W, ax_h / H])
    for yv, (_, r) in zip((1, 0), t.iterrows()):
        x0 = 0.0
        for key, _, color, txt in SEGMENTS:
            w = r[f"{key}_pct"]
            ax.barh(yv, w, left=x0, height=0.6, color=color, edgecolor="white", lw=2.2, zorder=2)
            lab = f"{w:.0f}%"
            if w >= MIN_INSIDE:
                ax.text(x0 + w / 2, yv, lab, ha="center", va="center", fontsize=11, color=txt)
            else:
                ax.text(x0, yv + 0.3 + 0.03, lab, ha="left", va="bottom", fontsize=10, color=style.INK)
            x0 += w
        ax.text(101.8, yv, f"n = {r.n_failures}", ha="left", va="center", fontsize=10.5, color=style.MUTED)
    ax.set_xlim(0, 100)
    ax.set_ylim(*ylim)
    ax.set_yticks([1, 0], [style.MODEL_LABEL[m] for m in t.model], fontsize=12)
    ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"], fontsize=12)
    ax.tick_params(axis="x", pad=6)
    ax.tick_params(axis="y", pad=4.5)
    ax.spines["bottom"].set_color(style.GRID)
    ax.spines["bottom"].set_linewidth(1.0)
    handles = [Patch(color=c, label=lab) for _, lab, c, _ in SEGMENTS]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.486, -0.2), ncol=3, fontsize=10.5,
              handlelength=1.1, handleheight=0.95, columnspacing=2.0, handletextpad=0.75, borderaxespad=0)
    style.save(fig, name, FIGURES)


def main() -> None:
    require_outputs()
    style.apply()
    for reasoning in ("on", "off"):
        name = f"results_2_failure_sources_reasoning_{reasoning}"
        t = table(reasoning)
        FIGURES.mkdir(parents=True, exist_ok=True)
        t.round(2).to_csv(FIGURES / f"{name}.csv", index=False)
        print(reasoning, t.round(1).to_string(index=False))
        plot(t, name)


if __name__ == "__main__":
    main()
