"""Paired bootstrap over base scenarios (the unit of independent sampling)."""

from __future__ import annotations

import numpy as np

N_BOOT = 2000
SEED = 0


def paired_bootstrap(diff: np.ndarray, bases: list[str], n: int = N_BOOT, seed: int = SEED) -> tuple[float, float, float]:
    """Mean of per-episode differences and its 95% CI, resampling base scenarios with replacement.

    `diff[k]` is method minus control on episode k, `bases[k]` its base scenario. Returns proportions.
    """
    diff = np.asarray(diff, dtype=float)
    order = sorted(set(bases))
    ix = {b: k for k, b in enumerate(order)}
    s, c = np.zeros(len(order)), np.zeros(len(order))
    for d, b in zip(diff, bases):
        s[ix[b]] += d
        c[ix[b]] += 1
    r = np.random.default_rng(seed).integers(0, len(order), (n, len(order)))
    boots = s[r].sum(1) / c[r].sum(1)
    return float(diff.mean()), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))
