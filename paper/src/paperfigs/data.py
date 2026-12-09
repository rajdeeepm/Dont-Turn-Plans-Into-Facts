"""Turn raw model outputs (outputs/<run>/*.jsonl) into the numbers each results figure plots.

All functions use the test split only. Rollout runs:
    reasoning off: outputs/<model>/rollouts.jsonl                        (one run of 1,540 episodes)
    reasoning on:  outputs/<model>-think{,-s1}/rollouts_full.jsonl       (two runs, averaged per episode)
Belief probes joined to rollouts:
    reasoning off: outputs/<model>/probes.jsonl;  reasoning on: outputs/<model>-think/probes.jsonl
QA panel: outputs/*/probes_panel.jsonl on data/scenarios/variants_panel.jsonl (the 640-item test subset).
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from p2f.eval.metrics import probe_frame
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import Variant

from .paths import OUTPUTS, SCENARIOS
from .stats import paired_bootstrap

CONTROL = "raw_history"
REASONING = ("off", "on")


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


@lru_cache(maxsize=None)
def test_variants() -> dict[str, Variant]:
    return {v.id: v for v in load_jsonl(SCENARIOS / "variants.jsonl", Variant) if v.split == "test"}


def rollout_files(model: str, reasoning: str) -> list[Path]:
    if reasoning == "off":
        return [OUTPUTS / model / "rollouts.jsonl"]
    return [OUTPUTS / f"{model}-think" / "rollouts_full.jsonl", OUTPUTS / f"{model}-think-s1" / "rollouts_full.jsonl"]


def probe_file(model: str, reasoning: str) -> Path:
    return OUTPUTS / (model if reasoning == "off" else f"{model}-think") / "probes.jsonl"


# ---------------------------------------------------------------- task success (Figure 3, 2b)

@lru_cache(maxsize=None)
def success_by_episode(model: str, reasoning: str) -> tuple[list[str], dict[str, np.ndarray]]:
    """Episode ids and, per condition, success averaged over runs. Only conditions that finished every episode."""
    V = test_variants()
    runs = defaultdict(list)
    for f in rollout_files(model, reasoning):
        for r in _jsonl(f):
            if r["variant"] in V:
                runs[(r["condition"], r["variant"])].append(float(r["metrics"]["success"]))
    ids = sorted(V)
    n_runs = len(rollout_files(model, reasoning))
    conds = sorted({c for c, _ in runs})
    y = {c: np.array([np.mean(runs[(c, i)]) for i in ids]) for c in conds
         if all(len(runs.get((c, i), [])) == n_runs for i in ids)}
    return ids, y


def success_delta(model: str, reasoning: str, condition: str) -> tuple[float, float, float]:
    """Condition minus plain history on the same episodes, in points, with a 95% paired-bootstrap CI."""
    ids, y = success_by_episode(model, reasoning)
    bases = [test_variants()[i].base_id for i in ids]
    mu, lo, hi = paired_bootstrap(y[condition] - y[CONTROL], bases)
    return 100 * mu, 100 * lo, 100 * hi


def control_success(model: str, reasoning: str) -> float:
    return 100 * success_by_episode(model, reasoning)[1][CONTROL].mean()


# ---------------------------------------------------------------- failure sources (Figure 2, 2b)

FAILURE_KINDS = ("wrong_belief", "said_done", "out_of_steps")


def failure_sources(model: str, reasoning: str) -> tuple[Counter, int]:
    """Split failed plain-history episode-runs by the same model's probe answers on the same item.

    wrong_belief: the location or completion probe was answered wrong under the rubric;
    said_done:    both right, but B said done with the goal unmet;
    out_of_steps: both right, but B used all its steps.
    Returns the counts and the number of plain-history episode-runs.
    """
    V = test_variants()
    probes = {r["variant"]: r["probes"] for r in _jsonl(probe_file(model, reasoning))
              if r["condition"] == CONTROL and r["variant"] in V}
    counts, total = Counter(), 0
    for f in rollout_files(model, reasoning):
        for r in _jsonl(f):
            if r["condition"] != CONTROL or r["variant"] not in V:
                continue
            total += 1
            m = r["metrics"]
            if m["success"]:
                continue
            p = probes[r["variant"]]
            if any(p[q]["score"] != "correct" for q in ("q_loc", "q_done")):
                counts["wrong_belief"] += 1
            elif m["false_done"]:
                counts["said_done"] += 1
            elif m["timeout"]:
                counts["out_of_steps"] += 1
            else:
                raise ValueError(f"failed episode with no failure kind: {r['variant']}")
    return counts, total


def belief_ceiling(model: str, reasoning: str) -> dict:
    """Could fixing wrong beliefs explain our gain?  needed = our gain / plain-history failure rate."""
    counts, total = failure_sources(model, reasoning)
    n_fail = sum(counts.values())
    fail_rate = n_fail / total
    gain = success_delta(model, reasoning, "ours")
    return {"fail_rate": 100 * fail_rate, "gain": gain[0], "gain_lo": gain[1], "gain_hi": gain[2],
            "wrong_belief": 100 * counts["wrong_belief"] / n_fail,
            "needed": gain[0] / fail_rate, "needed_lo": gain[1] / fail_rate, "needed_hi": gain[2] / fail_rate}


# ---------------------------------------------------------------- QA panel (Figure 1 table)

PANEL_CONDITIONS = ("raw_history", "speech_act_prompt", "evu_prompt", "ours_notype", "ours")
PANEL_METRICS = ("plan_as_fact", "unsupported", "stale", "error", "fam_error")


def _short(run: str) -> str:
    return re.sub(r"(-think|-free|-s\d+)+$", "", run)


@lru_cache(maxsize=None)
def panel_per_model() -> pd.DataFrame:
    """One row per model configuration, columns <condition>_<metric> (proportions).

    Same rules as scripts/analyze_panel.py: a condition whose prompt made >50% of answers invalid is dropped
    for that model (EVU on two models); one run per model, preferring the grammar-constrained run; models
    with >50% invalid answers overall are excluded.
    """
    V = {v.id: v for v in load_jsonl(SCENARIOS / "variants_panel.jsonl", Variant)}
    rows = []
    for f in sorted(OUTPUTS.glob("*/probes_panel.jsonl")):
        recs = _jsonl(f)
        if not recs:
            continue
        d = probe_frame(recs, V)
        d["error"] = 1 - d["correct"]
        d["fam_error"] = 1 - d["correct_family"]
        d["invalid"] = (d["answer"] == "invalid").astype(float)
        run = f.parent.name
        row = {"run": run, "short": _short(run), "invalid": d.invalid.mean(),
               "grammar": not run.endswith("-free") and "-think" not in run}
        for c in PANEL_CONDITIONS:
            dc = d[d.condition == c]
            broken = len(dc) and dc.invalid.mean() > 0.5
            for m in PANEL_METRICS:
                row[f"{c}_{m}"] = np.nan if (broken or not len(dc)) else dc[m].mean()
        rows.append(row)
    t = pd.DataFrame(rows).sort_values("grammar", ascending=False).drop_duplicates("short")
    return t[t.invalid <= 0.5].reset_index(drop=True)


def panel_means() -> pd.DataFrame:
    """Mean over model configurations, in %: rows = conditions, columns = metrics, plus n_models."""
    t = panel_per_model()
    out = pd.DataFrame({m: [100 * t[f"{c}_{m}"].mean() for c in PANEL_CONDITIONS] for m in PANEL_METRICS},
                       index=list(PANEL_CONDITIONS))
    out["n_models"] = [int(t[f"{c}_error"].notna().sum()) for c in PANEL_CONDITIONS]
    return out
