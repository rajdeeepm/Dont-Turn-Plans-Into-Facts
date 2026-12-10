"""Macros for the PARTNR-Dialog confirmation runs: pooled paired success differences (bootstrap over episodes) on
the test split (raw, raw2 = raw replicate, ours = message-time typing, oracle3 = decision-time check grounded in
the true state; 4 planners x 150) and on dev round 3 (ours3 / gate3 / oracle3; 3 planners x 100).

    python scripts/stage2/confirm_macros.py   # -> paper/acl/generated/confirm_macros.tex
"""

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def pooled(res: dict, a: str, b: str) -> tuple[float, float, float, int]:
    d = []
    for m in sorted({k.split("/")[0] for k in res}):
        A, B = res.get(f"{m}/{a}", {}), res.get(f"{m}/{b}", {})
        d += [(A[e]["kind"] == "success") - (B[e]["kind"] == "success") for e in set(A) & set(B)]
    d = np.array(d, float)
    idx = np.random.default_rng(0).integers(0, len(d), (5000, len(d)))
    bs = d[idx].mean(1)
    return 100 * d.mean(), 100 * np.percentile(bs, 2.5), 100 * np.percentile(bs, 97.5), len(d)


def fmt(t):
    return f"{t[0]:+.1f} [{t[1]:+.1f}, {t[2]:+.1f}]"


test = json.loads((ROOT / "outputs/partnr_dialog/confirm_test.json").read_text())
dev = json.loads((ROOT / "outputs/partnr_dialog/dev_round3.json").read_text())
mac = {
    "CfTestOracleRaw": pooled(test, "oracle3", "raw"), "CfTestOracleRawTwo": pooled(test, "oracle3", "raw2"),
    "CfTestOursRawTwo": pooled(test, "ours", "raw2"), "CfTestRawTwoRaw": pooled(test, "raw2", "raw"),
    "CfDevOursRaw": pooled(dev, "ours3", "raw"), "CfDevGateRaw": pooled(dev, "gate3", "raw"),
    "CfDevOracleRaw": pooled(dev, "oracle3", "raw"), "CfDevRawTwoRaw": pooled(dev, "raw2", "raw"),
}
out = "".join(f"\\newcommand{{\\{k}}}{{{fmt(v)}}}\n\\newcommand{{\\{k}Mean}}{{{v[0]:+.1f}}}\n" for k, v in mac.items())
out += f"\\newcommand{{\\CfTestN}}{{{mac['CfTestOracleRaw'][3]}}}\n\\newcommand{{\\CfDevN}}{{{mac['CfDevOracleRaw'][3]}}}\n"
(ROOT / "paper/acl/generated/confirm_macros.tex").write_text(out)
for k, v in mac.items():
    print(k, fmt(v), "n =", v[3])
