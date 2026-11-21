"""Stage 2 (PARTNR-Dialog) analysis: paired task outcomes per dialogue condition.

Inputs (copied from the DL box): outputs/partnr_dialog/<model>.jsonl, i.e. the results.jsonl that
`run_partnr_dialog.py --short <model> --summary` writes (one row per condition x episode).

An episode the planner crashed on counts as a failure (success 0, as the driver records it). An episode that
never finished (process timeout) is missing; differences are paired over the episodes present under every
condition, and the missing count is reported per condition.

    python scripts/stage2/analyze_partnr_dialog.py   # -> paper/generated/tab_partnr_dialog.tex, pd_macros.tex
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "paper/generated"
MODELS = {"gemma4_12b": ("Gemma-4-12B", "Gemma"), "qwen35_9b": ("Qwen3.5-9B", "Qwen")}
CONDS = [("raw", "Raw messages", "Raw"), ("prompt", "+ reminder (prompt only)", "Prompt"),
         ("ours", "\\textbf{Ours} (typed + ledger)", "Ours")]


def boot(d: np.ndarray, n: int = 5000, seed: int = 0) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    b = rng.choice(d, (n, len(d))).mean(1)
    return float(d.mean()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def pct(x: float) -> str:
    return f"{100 * x:.1f}"


def main() -> None:
    mac, res = {}, {}
    lines = ["\\begin{tabular}{l" + "rrr" * len(MODELS) + "}", "\\toprule",
             " & " + " & ".join(f"\\multicolumn{{3}}{{c}}{{{n}}}" for n, _ in MODELS.values()) + " \\\\",
             "Condition & " + " & ".join(["Success & Progress & $\\Delta$ succ."] * len(MODELS)) + " \\\\", "\\midrule"]
    rows = {c: [] for c, _, _ in CONDS}
    for m, (_, mt) in MODELS.items():
        f = ROOT / f"outputs/partnr_dialog/{m}.jsonl"
        if not f.exists():
            for c, _, _ in CONDS:
                rows[c] += ["--"] * 3
            continue
        df = pd.DataFrame([json.loads(l) for l in open(f)])
        dup = df.duplicated(["cond", "episode"]).sum()
        assert dup == 0, f"{m}: {dup} repeated (cond, episode) rows -- episode order was not fixed"
        df["success"] = df.success.fillna(0).astype(float)
        w = {col: df.pivot_table(index="episode", columns="cond", values=col) for col in ("success", "progress")}
        paired = w["success"].dropna()
        n = len(paired)
        mac[f"PdN{mt}"] = n
        res[m] = {"n_paired": n}
        for c, _, ct in CONDS:
            s = paired[c].mean()
            p = w["progress"].loc[paired.index, c].mean()  # NaN for crashed episodes: mean over the rest
            crashed = int(df[(df.cond == c)].crashed.sum())
            mac[f"PdSucc{ct}{mt}"], mac[f"PdProg{ct}{mt}"], mac[f"PdCrash{ct}{mt}"] = pct(s), pct(p), crashed
            mac[f"PdMissing{ct}{mt}"] = int(w["success"][c].isna().sum()) if c in w["success"] else n
            res[m][c] = {"success": s, "progress": p, "crashed": crashed}
            if c == "raw":
                d = "--"
            else:
                mu, lo, hi = boot((paired[c] - paired["raw"]).to_numpy())
                d = f"{100 * mu:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}]"
                mac[f"PdDiff{ct}{mt}"] = d
                res[m][f"{c}-raw"] = (mu, lo, hi)
            rows[c] += [pct(s), pct(p), d]
        mu, lo, hi = boot((paired["ours"] - paired["prompt"]).to_numpy())
        mac[f"PdDiffOursPrompt{mt}"] = f"{100 * mu:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}]"
        res[m]["ours-prompt"] = (mu, lo, hi)
    # what was said (partnr_dialog_messages.py --stats): surface act shares, pooled over conditions
    ms = ROOT / "outputs/partnr_dialog/message_stats.json"
    if ms.exists():
        st = json.loads(ms.read_text())
        for m, (_, mt) in MODELS.items():
            rs = [v for k, v in st.items() if k.startswith(m + "/")]
            n = sum(r["n_messages"] for r in rs)
            for key, name in (("plan_share", "Plan"), ("request_share", "Request"), ("claim_share", "Claim"),
                              ("question_share", "Question")):
                mac[f"Pd{name}Share{mt}"] = pct(sum(r[key] * r["n_messages"] for r in rs) / max(1, n))
            mac[f"PdMsgPerEp{mt}"] = f"{np.mean([r['messages_per_episode'] for r in rs]):.1f}"
            res.setdefault(m, {})["messages"] = {k.split("/")[1]: v for k, v in st.items() if k.startswith(m + "/")}
    for c, cname, _ in CONDS:
        lines.append(f"{cname} & " + " & ".join(rows[c]) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}"]
    GEN.mkdir(parents=True, exist_ok=True)
    (GEN / "tab_partnr_dialog.tex").write_text("\n".join(lines) + "\n")
    (GEN / "pd_macros.tex").write_text("".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in sorted(mac.items())))
    (GEN / "partnr_dialog.json").write_text(json.dumps(res, indent=1, default=float))
    print("\n".join(lines))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
