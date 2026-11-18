"""Build the fixed, stratified panel subset used for every model in the generality panel.

    python scripts/make_panel.py

Test-split only. Low and high load: 10 test bases x all 22 factor combinations each (440 variants);
wording-robustness set: 10 test bases x the 10 plan-type combinations x the two terse families (200).
Variant ids are unchanged, so panel results line up item-by-item with the main runs.
"""

from __future__ import annotations

import random
from pathlib import Path

from p2f.scenarios.expand import load_jsonl, save_jsonl
from p2f.scenarios.schema import BaseScenario, Variant

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data/scenarios"


def main(seed: int = 7, n_bases: int = 10) -> None:
    bases = [b for b in load_jsonl(D / "bases.jsonl", BaseScenario) if b.split == "test"]
    rng = random.Random(seed)
    pick = {b.id for b in rng.sample(bases, n_bases)}
    out = []
    for f in ("variants.jsonl", "variants_high.jsonl", "variants_wording.jsonl"):
        out += [v for v in load_jsonl(D / f, Variant) if v.base_id in pick]
    save_jsonl(out, D / "variants_panel.jsonl")
    print(f"panel: {len(out)} variants from test bases {sorted(pick)}")


if __name__ == "__main__":
    main()
