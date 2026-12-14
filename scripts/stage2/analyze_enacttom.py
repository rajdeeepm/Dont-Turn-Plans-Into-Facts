"""Stage 2 (EnactToM) analysis: task outcomes per condition and what the agents actually said.

Inputs (copied from the DL box): outputs/enacttom/<model>.jsonl (run_enacttom.py --summary) and
outputs/enacttom/messages.jsonl (enacttom_messages.py).

    python scripts/stage2/analyze_enacttom.py   # -> paper/acl/generated/tab_enacttom.tex, enact_macros.tex
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "paper/acl/generated"
MODELS = {"gemma4_12b": ("Gemma-4-12B", "Gemma"), "qwen35_9b": ("Qwen3.5-9B", "Qwen")}
CONDS = [("raw", "Raw messages", "Raw"), ("prompt", "+ reminder (prompt only)", "Prompt"),
         ("ours", "\\textbf{Ours} (typed + ledger)", "Ours")]
ACT = {"completion report": "report", "intention": "intention", "prediction": "prediction", "request": "request",
       "hedged guess": "inference", "correction": "correction"}
CLAIM = re.compile(r"\b(?:all (?:tasks|done)|tasks? (?:is|are) (?:complete|done)|i have (?:placed|moved|put|opened|"
                   r"closed|picked)|i(?:'ve| have) (?:done|finished|completed)|done!|completed)\b", re.I)


def boot(d: np.ndarray, n: int = 5000, seed: int = 0) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    b = rng.choice(d, (n, len(d))).mean(1)
    return float(d.mean()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def pct(x: float) -> str:
    return f"{100 * x:.1f}"


def main() -> None:
    mac, res = {}, {}
    msgs = pd.DataFrame([json.loads(l) for l in open(ROOT / "outputs/enacttom/messages.jsonl")])
    msgs = msgs[msgs.model.isin(MODELS)]
    msgs["claim"] = msgs.text.str.contains(CLAIM)
    lines = ["\\begin{tabular}{l" + "rrr" * len(MODELS) + "}", "\\toprule",
             " & " + " & ".join(f"\\multicolumn{{3}}{{c}}{{{n}}}" for n, _ in MODELS.values()) + " \\\\",
             "Condition & " + " & ".join(["Success & Progress & $\\Delta$ succ."] * len(MODELS)) + " \\\\", "\\midrule"]
    rows = {c: [] for c, _, _ in CONDS}
    for m, (mname, mt) in MODELS.items():
        df = pd.DataFrame([json.loads(l) for l in open(ROOT / f"outputs/enacttom/{m}.jsonl")])
        df["key"] = df.split + "/" + df.task
        df["success"] = df.success.astype(float)
        w = {col: df.pivot_table(index="key", columns="cond", values=col) for col in ("success", "progress")}
        n = int(w["success"].dropna().shape[0])
        mac[f"EnN{mt}"] = n
        res[m] = {"n_tasks": n}
        for c, _, ct in CONDS:
            s, p = w["success"][c].mean(), w["progress"][c].mean()
            mac[f"EnSucc{ct}{mt}"], mac[f"EnProg{ct}{mt}"] = pct(s), pct(p)
            if c == "raw":
                d = "--"
            else:
                mu, lo, hi = boot((w["success"][c] - w["success"]["raw"]).dropna().to_numpy())
                d = f"{100 * mu:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}]"
                mac[f"EnDiff{ct}{mt}"] = d
                res[m][f"{c}-raw"] = (mu, lo, hi)
            rows[c] += [pct(s), pct(p), d]
        # what was said: tagged acts in `ours`, message volume and completion claims in every condition
        mm = msgs[msgs.model == m]
        o = mm[mm.cond == "ours"].act.map(ACT).fillna("untagged")
        dist = o.value_counts(normalize=True)
        for a in ("request", "report", "intention", "prediction", "inference", "correction"):
            mac[f"EnAct{a.capitalize()}{mt}"] = pct(dist.get(a, 0.0))
        mac[f"EnPlanShare{mt}"] = pct(dist.get("intention", 0) + dist.get("prediction", 0))
        mac[f"EnMsgPerRun{mt}"] = f"{len(mm[mm.cond == 'raw']) / n:.1f}"
        mac[f"EnClaimShare{mt}"] = pct(mm.claim.mean())
        res[m]["acts_ours"] = dist.round(4).to_dict()
    for c, cname, _ in CONDS:
        lines.append(f"{cname} & " + " & ".join(rows[c]) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    GEN.mkdir(parents=True, exist_ok=True)
    (GEN / "tab_enacttom.tex").write_text("\n".join(lines) + "\n")
    (GEN / "enact_macros.tex").write_text("".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in mac.items()))
    (GEN / "enacttom.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))
    print({k: v for k, v in mac.items() if "Act" in k or "Plan" in k or "Msg" in k or "Claim" in k})


if __name__ == "__main__":
    main()
