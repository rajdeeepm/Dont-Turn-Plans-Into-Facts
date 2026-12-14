"""Results Figure 1 (bottom): belief-probe error rates averaged over the 29-configuration model panel.

    python paper/scripts/results_1_qa_panel_table.py
    -> paper/acl/figures/results/results_1_qa_panel_table.{png,pdf,csv}   (slide figure)
       paper/acl/generated/tab_panel_means.tex                              (same table for the paper, booktabs)

The QA diagram above the table is drawn in drawio; this script makes only the table. Each cell is the mean over
model configurations of the per-model rate (%) on the 640-item panel test set (lower is better):
    Plan-as-fact    "yes" after A only stated a plan / request / prediction and B saw nothing since
    Unsupported     "yes" where the gold does not allow "yes" (plan-as-fact and stale are subsets)
    Stale           "yes" to location after a correction or a contradicting observation
    Error (rubric)  answer not in the hand-written rubric's accepted set
    Error (family)  answer differs from the rubric-free family label
EVU broke the output format on two models, so its row averages 27 (marked *). Best value per column in bold;
our row in dark ink.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from paperfigs import data, style  # noqa: E402
from paperfigs.paths import FIGURES, REPO, require_outputs  # noqa: E402

GENERATED = REPO / "paper" / "acl" / "generated"

ROWS = [("raw_history", "Plain history"), ("speech_act_prompt", "Speech-act prompt"), ("evu_prompt", "EVU prompt"),
        ("ours_notype", "Ours, no act labels"), ("ours", "Ours")]
PAPER_LABEL = {"raw_history": "Raw history", "ours_notype": "\\quad$-$ act types"}  # paper table wording
COLUMNS = [("plan_as_fact", "Plan-as-\nfact"), ("unsupported", "Unsup-\nported"), ("stale", "Stale"),
           ("error", "Error\n(rubric)"), ("fam_error", "Error\n(family)")]

# geometry in pixels at 220 dpi (measured from the slide figure)
W_PX, H_PX = 1845, 721
X_LABEL, X_RULE0, X_RULE1 = 53, 33, 1810
X_COL0, DX_COL = 691, 248.7
Y_HEADER, Y_RULE, Y_ROW0, DY_ROW, Y_FOOT = 80, 139, 193, 94.2, 665


def plot(t: pd.DataFrame, name: str) -> None:
    fig = plt.figure(figsize=(W_PX / style.DPI, H_PX / style.DPI))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W_PX)
    ax.set_ylim(H_PX, 0)
    ax.axis("off")
    n_all = t.n_models.max()
    best = {m: t[m].round(1).min() for m, _ in COLUMNS}

    for k, (_, head) in enumerate(COLUMNS):
        ax.text(X_COL0 + k * DX_COL, Y_HEADER, head, ha="center", va="center", fontsize=13.3, color=style.MUTED,
                linespacing=1.25)
    ax.plot([X_RULE0, X_RULE1], [Y_RULE, Y_RULE], color=style.MUTED, lw=1.0)

    for i, (cond, label) in enumerate(ROWS):
        y = Y_ROW0 + i * DY_ROW
        ours = cond == "ours"
        if ours:
            ax.add_patch(plt.Rectangle((X_RULE0, y - DY_ROW / 2), X_RULE1 - X_RULE0, DY_ROW, color=style.HIGHLIGHT,
                                       lw=0, zorder=0))
            ax.plot([X_RULE0, X_RULE1], [y + DY_ROW / 2, y + DY_ROW / 2], color=style.GRID, lw=1.2)
        if t.loc[cond, "n_models"] < n_all:
            label += "*"
        ax.text(X_LABEL, y, label, ha="left", va="center", fontsize=14.45, color=style.INK,
                fontweight="bold" if ours else "normal")
        for k, (m, _) in enumerate(COLUMNS):
            v = round(t.loc[cond, m], 1)
            is_best = v == best[m]
            ax.text(X_COL0 + k * DX_COL, y, f"{v:.1f}", ha="center", va="center", fontsize=14.5,
                    color=style.INK if (is_best or ours) else style.MUTED, fontweight="bold" if is_best else "normal")

    foot = f"% of probes, mean of {n_all} models (lower is better)."
    short = sorted({int(n) for n in t.n_models if n < n_all})
    if short:
        foot += "  " + "  ".join(f"*{n} models" for n in short)
    ax.text(X_LABEL, Y_FOOT, foot, ha="left", va="center", fontsize=11.45, color=style.MUTED)
    FIGURES.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):  # fixed canvas, no tight crop, so it drops into the drawio layout unchanged
        fig.savefig(FIGURES / f"{name}.{ext}", dpi=style.DPI)
    plt.close(fig)
    print("wrote", FIGURES / f"{name}.png")


def latex(t: pd.DataFrame) -> str:
    """Booktabs version of the same table: best per column bold, our row bold label, * rows with fewer models."""
    n_all = int(t.n_models.max())
    best = {m: t[m].round(1).min() for m, _ in COLUMNS}
    heads = ["PaF$\\downarrow$", "Unsup.$\\downarrow$", "Stale$\\downarrow$", "Rubric$\\downarrow$",
             "Family$\\downarrow$"]
    lines = ["\\begin{tabular}{l rrrrr}", "\\toprule",
             " & & & & \\multicolumn{2}{c}{Error} \\\\", "\\cmidrule(lr){5-6}",
             " & " + " & ".join(heads) + " \\\\", "\\midrule"]
    paper_rows = ROWS[:3] + [ROWS[4], ROWS[3]]  # as in Table 2: ablation indented under Ours
    for cond, label in paper_rows:
        label = PAPER_LABEL.get(cond, label)
        if t.loc[cond, "n_models"] < n_all:
            label += "$^*$"
        if cond == "ours":
            label = f"\\textbf{{{label}}}"
        cells = []
        for m, _ in COLUMNS:
            v = round(t.loc[cond, m], 1)
            cells.append(f"\\textbf{{{v:.1f}}}" if v == best[m] else f"{v:.1f}")
        lines.append(label + " & " + " & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    return "\n".join(lines) + "\n"


def main() -> None:
    require_outputs()
    style.apply()
    t = data.panel_means()
    name = "results_1_qa_panel_table"
    FIGURES.mkdir(parents=True, exist_ok=True)
    t.round(2).to_csv(FIGURES / f"{name}.csv")
    print(t.round(1).to_string())
    plot(t, name)
    GENERATED.mkdir(parents=True, exist_ok=True)
    (GENERATED / "tab_panel_means.tex").write_text(latex(t))
    print("wrote", GENERATED / "tab_panel_means.tex")


if __name__ == "__main__":
    main()
