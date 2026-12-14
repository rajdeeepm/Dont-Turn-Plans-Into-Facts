"""Replay failed simulator episodes with one component of the agent changed.

NOTE: `ours`/`ours_gold` add a belief summary AND planning advice, so they are not a pure belief correction; compare
with `ours_notype_guided` (advice only). Wording below that says do(belief) predates this correction.

In every rollout the prefix is replayed deterministically and the partner follows a fixed script, so the world
and the partner are held fixed across conditions; only agent B's context differs. For a variant v:

  Y0(v)      raw history (factual episode)
  Y_B*(v)    do(belief = gold): raw history + the belief state built from GOLD speech-act records (`ours_gold`)
  Y_B^(v)    do(belief = parsed): the deployable tracker (`ours`), parser errors included
  Y_S(v)     do(world state revealed): true object locations given by an oracle (`oracle_state`)
  Y_A(v)     do(action = verify): raw history, but B first walks to / opens the contested target
             (`raw_history_verify`, run with --tag cf), then acts on its own

Rescue rate = P(Y_I = 1 | Y0 = 0); harm rate = P(Y_I = 0 | Y0 = 1). Belief errors come from the same model's
probes on the same variant under raw history (q_loc / q_done answered wrong). The causal belief-error rate is the
share of belief errors whose correction (do(B*)) turns a failure into a success.

Caveat: B's LLM is decoded greedily but vLLM is not batch-invariant, so a re-run of raw history can itself change
outcomes. That noise floor is measured separately (raw replicate, `--replicate` runs) and reported next to rescue.

    python scripts/counterfactual_rescue.py   # -> paper/acl/generated/{tab_rescue.tex, rescue.csv, rescue_macros.tex}
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import Variant

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "paper/acl/generated"
MODELS = {"qwen35_9b": "Qwen3.5-9B", "gemma4_12b": "Gemma-4-12B"}
# ours/ours_gold add a belief summary AND planning advice; ours_notype_guided is the advice without act types, so the
# contrast with it (not with raw history) is what speech-act typing contributes.
INTERVENTIONS = {"ours_gold": "typed summary (gold acts)", "ours": "typed summary (parsed acts)",
                 "ours_notype_guided": "advice only, no act types", "ours_notype": "untyped memory, no advice",
                 "evu_prompt": "EVU prompt", "speech_act_prompt": "speech-act prompt",
                 "oracle_state": "do(world state shown)", "raw_history_verify": "do(action = verify first)",
                 "raw_history_rep": "raw re-run (noise)"}


def boot(x: np.ndarray, base: np.ndarray, n: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    if len(x) == 0:
        return (np.nan, np.nan, np.nan)
    d = pd.DataFrame({"x": x, "b": base}).groupby("b")["x"].agg(["sum", "count"])
    s, c = d["sum"].to_numpy(), d["count"].to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(s), (n, len(s)))
    b = s[idx].sum(1) / np.maximum(c[idx].sum(1), 1)
    return float(s.sum() / c.sum()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def load(model: str, V: dict) -> pd.DataFrame:
    roll = {}
    for f in ("rollouts.jsonl", "rollouts_cf.jsonl", "rollouts_rep.jsonl"):
        p = ROOT / "outputs" / model / f
        if not p.exists():
            continue
        for line in p.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                cond = r["condition"] + ("_rep" if f == "rollouts_rep.jsonl" else "")
                roll[(r["variant"], cond)] = r["metrics"]
    probes = {}
    for line in (ROOT / "outputs" / model / "probes.jsonl").read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            if r["condition"] == "raw_history":
                probes[r["variant"]] = r["probes"]
    rows = []
    for vid, v in V.items():
        if v.split != "test" or (vid, "raw_history") not in roll:
            continue
        m0 = roll[(vid, "raw_history")]
        pr = probes.get(vid, {})
        wrong = [q for q in ("q_loc", "q_done") if q in pr and pr[q]["score"] != "correct"]
        row = dict(variant=vid, base=v.base_id, act=v.factors.act_type, happened=v.factors.happened,
                   obs=v.factors.observation, y0=float(m0["success"]), false_done0=float(m0["false_done"]),
                   timeout0=float(m0["timeout"]), belief_wrong=float(bool(wrong)) if pr else np.nan,
                   unsupported=float(any(pr[q]["score"] == "unsupported" for q in wrong)) if pr else np.nan)
        for c in INTERVENTIONS:
            row[c] = float(roll[(vid, c)]["success"]) if (vid, c) in roll else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    V = {v.id: v for v in load_jsonl(ROOT / "data/scenarios/variants.jsonl", Variant)}
    out, mac, lines = [], {}, []
    pct = lambda x: "--" if pd.isna(x) else f"{100 * x:.1f}"  # noqa: E731
    lines += ["\\begin{tabular}{llrrrr}", "\\toprule",
              "Model & Intervention & failures & rescue & harm & net $\\Delta$ succ. \\\\", "\\midrule"]
    for model, name in MODELS.items():
        df = load(model, V)
        fail, succ = df[df.y0 == 0], df[df.y0 == 1]
        print(f"\n{name}: {len(df)} test variants, raw success {df.y0.mean():.3f}, {len(fail)} failures "
              f"({int(fail.false_done0.sum())} false done, {int(fail.timeout0.sum())} timeouts)")
        for c, cname in INTERVENTIONS.items():
            f, s = fail.dropna(subset=[c]), succ.dropna(subset=[c])
            if f.empty:
                continue
            rescue = boot(f[c].to_numpy(), f.base.to_numpy())
            harm = boot(1 - s[c].to_numpy(), s.base.to_numpy())
            both = df.dropna(subset=[c])
            net = boot((both[c] - both.y0).to_numpy(), both.base.to_numpy())
            out.append(dict(model=model, intervention=c, n_fail=len(f), rescue=rescue[0], rescue_lo=rescue[1],
                            rescue_hi=rescue[2], harm=harm[0], net=net[0], net_lo=net[1], net_hi=net[2]))
            print(f"  {cname:24s} rescue {pct(rescue[0])}% [{pct(rescue[1])}, {pct(rescue[2])}]  "
                  f"harm {pct(harm[0])}%  net {100 * net[0]:+.1f} pp [{100 * net[1]:+.1f}, {100 * net[2]:+.1f}]")
            lines.append(f"{name} & {cname} & {len(f)} & {pct(rescue[0])} & {pct(harm[0])} & "
                         f"{100 * net[0]:+.1f} \\\\")
            key = model.replace("_", "").replace("qwen359b", "Qwen").replace("gemma412b", "Gemma")
            mac[f"Rescue{key}{c.replace('_', '').title()}"] = pct(rescue[0])
        # which failures are caused by belief errors?
        b = fail.dropna(subset=["belief_wrong", "ours_gold"])
        for flag, lab in ((1.0, "with a belief error"), (0.0, "with correct beliefs")):
            d = b[b.belief_wrong == flag]
            if len(d):
                r = boot(d.ours_gold.to_numpy(), d.base.to_numpy())
                print(f"  failures {lab:22s}: n={len(d):4d}  rescued by do(B*) {pct(r[0])}% [{pct(r[1])}, {pct(r[2])}]")
        errs = df.dropna(subset=["belief_wrong", "ours_gold"])
        errs = errs[errs.belief_wrong == 1]
        causal = ((errs.y0 == 0) & (errs.ours_gold == 1)).mean() if len(errs) else np.nan
        inconseq = (errs.y0 == 1).mean() if len(errs) else np.nan
        print(f"  belief errors (raw probes): {len(errs)}; causal (fail -> rescued by do(B*)) {pct(causal)}%; "
              f"inconsequential (raw episode succeeded anyway) {pct(inconseq)}%")
        mac[f"CausalBelief{model.replace('_', '').replace('qwen359b', 'Qwen').replace('gemma412b', 'Gemma')}"] = pct(causal)
        print("  rescue by do(B*) per act type:",
              fail.dropna(subset=["ours_gold"]).groupby("act").ours_gold.agg(["mean", "count"]).round(2).to_dict("index"))
        lines.append("\\midrule")
    lines[-1] = "\\bottomrule"
    lines.append("\\end{tabular}")
    GEN.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(out).to_csv(GEN / "rescue.csv", index=False)
    (GEN / "tab_rescue.tex").write_text("\n".join(lines) + "\n")
    (GEN / "rescue_macros.tex").write_text("".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in sorted(mac.items())))


if __name__ == "__main__":
    main()
