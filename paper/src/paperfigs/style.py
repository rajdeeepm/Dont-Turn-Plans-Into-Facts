"""Look shared by all results figures: white background, DejaVu Sans, one blue for ours, one orange for advice."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BLUE = "#257de0"  # ours
ORANGE = "#f47230"  # advice, no labels / "said done anyway"
GRAY = "#b3b3b3"  # other methods
LIGHT_GRAY = "#d9d9d9"
INK = "#191919"
MUTED = "#666666"
GRID = "#e6e6e6"
HIGHLIGHT = "#eef4fc"  # background of our row in tables

DPI = 220
MODEL_LABEL = {"qwen35_9b": "Qwen3.5-9B", "gemma4_12b": "Gemma-4-12B"}
MODELS = ("qwen35_9b", "gemma4_12b")


def apply() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 11,
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
        "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "text.color": INK,
        "xtick.color": MUTED, "ytick.color": INK, "xtick.labelcolor": MUTED, "ytick.labelcolor": INK,
        "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
        "xtick.major.size": 0, "ytick.major.size": 0,
        "axes.grid": False, "grid.color": GRID, "grid.linewidth": 1.0, "axes.axisbelow": True,
        "legend.frameon": False,
    })


def save(fig, name: str, out: Path) -> None:
    """Write <name>.png (220 dpi) and <name>.pdf next to each other."""
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(out / f"{name}.{ext}", dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    print("wrote", out / f"{name}.png")
