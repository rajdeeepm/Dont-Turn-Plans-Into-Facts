"""Do checkpoint beliefs predict behaviour?  Links probe answers to independent rollouts.

Probes and rollouts are separate runs on the same (variant, condition). Item level: rollout success
and false-"done" rate split by whether the probed belief "is the task done?" was correct. Condition
level: Spearman rank correlation, across conditions, between mean belief accuracy (rubric gold or
family gold) and rollout success.

    python scripts/belief_behavior.py   # -> paper/acl/generated/belief_behavior.json, bb_macros.tex
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from p2f.eval.metrics import probe_frame, rollout_frame
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import Variant

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "paper/acl/generated"
MODELS = {"qwen35_9b": "Qwen", "gemma4_12b": "Gemma"}


def spearman(a: pd.Series, b: pd.Series) -> float:
    return float(a.rank().corr(b.rank()))


def main() -> None:
    V = {v.id: v for f in ("variants.jsonl", "variants_high.jsonl")
         for v in load_jsonl(ROOT / f"data/scenarios/{f}", Variant)}
    res, macros = {}, {}
    for m, tag in MODELS.items():
        P = probe_frame([json.loads(l) for l in open(ROOT / f"outputs/{m}/probes.jsonl")], V)
        R = rollout_frame([json.loads(l) for l in open(ROOT / f"outputs/{m}/rollouts.jsonl")], V)
        P, R = P[P.split == "test"], R[R.split == "test"]
        j = R.merge(P[P.q == "q_done"][["variant", "condition", "correct", "correct_family"]],
                    on=["variant", "condition"])
        item = {}
        for c in ("correct", "correct_family"):
            g = j.dropna(subset=[c]).groupby(c)[["success", "false_done"]].mean()
            item[c] = {"right": g.loc[1.0].to_dict(), "wrong": g.loc[0.0].to_dict()}
        a = P.groupby("condition")[["correct", "correct_family"]].mean().join(
            R.groupby("condition")[["success", "false_done"]].mean()).dropna()
        cond = {"n_conditions": len(a), "rho_family_success": spearman(a.correct_family, a.success),
                "rho_rubric_success": spearman(a.correct, a.success)}
        res[m] = {"item": item, "condition": cond}
        f = item["correct_family"]
        macros.update({
            f"BB{tag}SuccRight": f"{100 * f['right']['success']:.0f}", f"BB{tag}SuccWrong": f"{100 * f['wrong']['success']:.0f}",
            f"BB{tag}FdRight": f"{100 * f['right']['false_done']:.0f}", f"BB{tag}FdWrong": f"{100 * f['wrong']['false_done']:.0f}",
            f"BB{tag}RhoFam": f"{cond['rho_family_success']:.2f}", f"BB{tag}RhoRubric": f"{cond['rho_rubric_success']:.2f}"})
        print(m, json.dumps(res[m], indent=1))
    GEN.mkdir(parents=True, exist_ok=True)
    (GEN / "belief_behavior.json").write_text(json.dumps(res, indent=1))
    (GEN / "bb_macros.tex").write_text("".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in macros.items()))
    print("wrote", GEN / "bb_macros.tex")


if __name__ == "__main__":
    main()
