"""Inter-annotator agreement (Cohen's kappa on act types) and agreement with the rubric gold.

    python scripts/annotation_agreement.py annotations/sheet_annotator1.csv annotations/sheet_annotator2.csv
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import Variant


def read(path: str) -> dict[str, dict]:
    with open(path) as fh:
        rows = list(csv.reader(fh))
    head = rows[0]
    return {r[0]: dict(zip(head, r)) for r in rows[1:]}


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(a) | set(b)) / n ** 2
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def main(p1: str, p2: str) -> None:
    variants = {v.id: v for v in load_jsonl(Path("data/scenarios/variants.jsonl"), Variant)}
    ids = [x.strip() for x in Path("annotations/sample_ids.txt").read_text().splitlines() if x.strip()]
    opaque = {f"i{n + 1:03d}": vid for n, vid in enumerate(ids)}
    s1, s2 = read(p1), read(p2)
    acts1, acts2, gold_ok, n = [], [], Counter(), 0
    for item, r1 in s1.items():
        r2 = s2.get(item)
        v = variants[opaque.get(item, item)]
        if not r2 or not r1["act_types (one per message)"].strip() or not r2["act_types (one per message)"].strip():
            continue
        n += 1
        a1 = [x.strip() for x in r1["act_types (one per message)"].split(";")]
        a2 = [x.strip() for x in r2["act_types (one per message)"].split(";")]
        gold_acts = [r.act_type for r in v.gold_records]
        for x, y in zip(a1, a2):
            acts1.append(x)
            acts2.append(y)
        for who, r, a in (("A1", r1, a1), ("A2", r2, a2)):
            gold_ok[f"{who}_acts"] += a == gold_acts
            gold_ok[f"{who}_loc"] += r["loc_answer (yes/no/unknown)"].strip() in v.gold.probes["q_loc"].acceptable
            gold_ok[f"{who}_done"] += r["done_answer (yes/no/unknown)"].strip() in v.gold.probes["q_done"].acceptable
    if not n:
        print("no doubly-annotated items yet")
        return
    print(f"items annotated by both: {n}")
    print(f"act-type Cohen's kappa: {kappa(acts1, acts2):.3f} (raw agreement {sum(x == y for x, y in zip(acts1, acts2)) / len(acts1):.3f})")
    for k, c in sorted(gold_ok.items()):
        print(f"agreement with rubric gold, {k}: {c / n:.3f}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
