"""Aggregate probe and rollout results into per-condition metrics, with paired bootstrap CIs.

Probe metrics (per probe question, over eligible variants):
  unsupported   answer asserts a state change that is not warranted ("yes" when "yes" is not acceptable)
  missed        answer fails to adopt a warranted belief (other non-acceptable answers)
  plan_as_fact  unsupported "yes" to q_loc or q_done after an intention / prediction / request
  stale         unsupported "yes" to q_loc after a correction or a contradicting observation
Rollout metrics: success@budget, false "done", redundant actions, verification actions, questions,
message words, invalid actions, steps.
Confidence intervals: paired bootstrap over base scenarios (the unit of independent sampling).
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

PLAN_ACTS = ("intention", "prediction", "request")


def load_results(path: str | Path) -> list[dict]:
    with Path(path).open() as fh:
        return [json.loads(line) for line in fh if line.strip()]


_FAMILY: dict | None = None


def family_gold() -> dict:
    """Rubric-free gold (scripts/make_family_gold.py): variant id -> {p_true, label}."""
    global _FAMILY
    if _FAMILY is None:
        p = Path(__file__).resolve().parents[3] / "data/scenarios/family_gold.json"
        _FAMILY = json.loads(p.read_text()) if p.exists() else {}
    return _FAMILY


def probe_frame(results: list[dict], variants: dict) -> pd.DataFrame:
    rows = []
    for r in results:
        v = variants[r["variant"]]
        f = v.factors
        for q, p in r["probes"].items():
            rows.append(dict(model=r["model"], condition=r["condition"], variant=r["variant"], base=v.base_id,
                             split=v.split, load=f.load, act=f.act_type, ckind=f.correction_kind, happened=f.happened,
                             obs=f.observation, warrant=v.gold.warrant, q=q, answer=p["answer"], score=p["score"]))
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["vset"] = np.where(df.variant.str.contains(r"-f[01]$"), "wording", "main")
    df["fam"] = df.variant.map(lambda x: variants[x].factors.paraphrase_family)
    df["correct"] = (df.score == "correct").astype(float)
    fam = family_gold()
    lab = df.variant.map(lambda x: fam.get(x, {}).get("label"))
    df["correct_family"] = np.where(df.q.isin(["q_loc", "q_done"]) & lab.notna(),
                                    (df.answer == lab).astype(float), np.nan)
    df["unsupported"] = (df.score == "unsupported").astype(float)
    df["missed"] = (df.score == "missed").astype(float)
    df["plan_as_fact"] = np.where(df.act.isin(PLAN_ACTS) & df.q.isin(["q_loc", "q_done"]) & (df.obs == "none"),
                                  df.unsupported, np.nan)
    df["stale"] = np.where(((df.act == "correction") | (df.obs == "contradict")) & (df.q == "q_loc"),
                           df.unsupported, np.nan)
    return df


def rollout_frame(results: list[dict], variants: dict) -> pd.DataFrame:
    rows = []
    for r in results:
        v = variants[r["variant"]]
        f = v.factors
        m = r["metrics"]
        rows.append(dict(model=r["model"], condition=r["condition"], variant=r["variant"], base=v.base_id,
                         split=v.split, load=f.load, act=f.act_type, happened=f.happened, obs=f.observation,
                         **{k: float(m[k]) for k in ("success", "false_done", "timeout", "redundant_actions",
                                                     "verification_actions", "questions_asked", "message_words",
                                                     "invalid_actions", "steps", "b_did_contested_transfer")}))
    df = pd.DataFrame(rows)
    if not df.empty:
        df["vset"] = np.where(df.variant.str.contains(r"-f[01]$"), "wording", "main")
    return df


def parser_frame(results: list[dict], variants: dict) -> pd.DataFrame:
    """Parser accuracy against gold speech-act records (from the `ours` probe runs)."""
    rows = []
    for r in results:
        if r["condition"] != "ours":
            continue
        v = variants[r["variant"]]
        for pred, gold in zip(r.get("parsed", []), v.gold_records):
            rows.append(dict(model=r["model"], variant=r["variant"], gold_act=gold.act_type, pred_act=pred["act_type"],
                             act_ok=pred["act_type"] == gold.act_type,
                             obj_ok=pred["object"] == gold.object, loc_ok=pred["location"] == gold.location,
                             corr_ok=pred["corrects_previous"] == gold.corrects_previous))
    return pd.DataFrame(rows)


def bootstrap_mean(df: pd.DataFrame, col: str, n: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    """Mean with a 95% CI, resampling base scenarios."""
    d = df.dropna(subset=[col])
    if d.empty:
        return (np.nan, np.nan, np.nan)
    per_base = d.groupby("base")[col].agg(["sum", "count"])
    s, c = per_base["sum"].to_numpy(), per_base["count"].to_numpy()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), size=(n, len(s)))
    boots = s[idx].sum(1) / c[idx].sum(1)
    return float(s.sum() / c.sum()), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


def paired_diff(df: pd.DataFrame, col: str, cond_a: str, cond_b: str, n: int = 2000,
                seed: int = 0) -> tuple[float, float, float]:
    """Mean(cond_a) - mean(cond_b) on the same items, CI from resampling base scenarios."""
    d = df.dropna(subset=[col])
    key = ["variant", "q"] if "q" in d.columns else ["variant"]
    a = d[d.condition == cond_a].set_index(key)[[col, "base"]]
    b = d[d.condition == cond_b].set_index(key)[[col]]
    j = a.join(b, rsuffix="_b", how="inner")
    if j.empty:
        return (np.nan, np.nan, np.nan)
    j["diff"] = j[col] - j[f"{col}_b"]
    per_base = j.groupby("base")["diff"].agg(["sum", "count"])
    s, c = per_base["sum"].to_numpy(), per_base["count"].to_numpy()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(s), size=(n, len(s)))
    boots = s[idx].sum(1) / c[idx].sum(1)
    return float(s.sum() / c.sum()), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


def fmt(m: tuple[float, float, float], pct: bool = True) -> str:
    if np.isnan(m[0]):
        return "–"
    k = 100 if pct else 1
    return f"{m[0] * k:.1f} [{m[1] * k:.1f}, {m[2] * k:.1f}]"


def summary_table(df: pd.DataFrame, cols: list[str], by=("model", "condition"), pct: bool = True,
                  filt=None) -> pd.DataFrame:
    rows = defaultdict(dict)
    for keys, g in df.groupby(list(by), sort=False):
        if filt is not None:
            g = filt(g)
        for c in cols:
            rows[keys][c] = fmt(bootstrap_mean(g, c), pct)
    out = pd.DataFrame.from_dict(rows, orient="index")
    out.index = pd.MultiIndex.from_tuples(out.index, names=list(by))
    return out
