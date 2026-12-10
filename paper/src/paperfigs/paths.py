"""Repository locations used by the figure scripts."""

from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
OUTPUTS = REPO / "outputs"  # raw model outputs (bash scripts/unpack_results.sh)
SCENARIOS = REPO / "data" / "scenarios"
FIGURES = REPO / "paper" / "acl" / "figures" / "results"


def require_outputs() -> None:
    if not (OUTPUTS / "qwen35_9b" / "rollouts.jsonl").exists():
        raise SystemExit(f"raw outputs missing under {OUTPUTS}; run: bash scripts/unpack_results.sh")
