"""Score the blind double annotation exported from the annotation page's database.

Export (from a Claude session): ArtifactData list of `labels` and of each `labels/<id>/items`
with out_dir=annotations/export, which writes annotations/export/labels/<id>/items/<item>.json.

    python scripts/score_annotations.py annotations/export

Reports per-annotator completion, Cohen's kappa between the two annotators on speech-act labels
and on the two probe answers, and each annotator's agreement with the rubric gold.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import Variant

ROOT = Path(__file__).resolve().parents[1]


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    if n == 0:
        return float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(a) | set(b)) / n ** 2
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def body(path: Path) -> dict:
    d = json.loads(path.read_text())
    return d.get("data", d)  # tolerate either a bare body or {data: ...}


def main(export: str) -> None:
    item_map = json.loads((ROOT / "annotations/item_map.json").read_text())
    variants = {v.id: v for f in ("variants.jsonl", "variants_high.jsonl")
                for v in load_jsonl(ROOT / f"data/scenarios/{f}", Variant)}
    annot: dict[str, dict[str, dict]] = {}
    for f in Path(export).glob("labels/*/items/*.json"):
        annot.setdefault(f.parent.parent.name, {})[f.stem] = body(f)
    if not annot:
        print("no labels exported yet")
        return
    names = sorted(annot, key=lambda u: -len(annot[u]))
    for u in names:
        print(f"annotator {u[:10]}…: {len(annot[u])} items")
    for u in names:
        ok = Counter()
        for item, lab in annot[u].items():
            v = variants[item_map[item]]
            ok["acts"] += lab.get("acts") == [r.act_type for r in v.gold_records]
            ok["loc"] += lab.get("loc") in v.gold.probes["q_loc"].acceptable
            ok["done"] += lab.get("done") in v.gold.probes["q_done"].acceptable
            ok["n"] += 1
        print(f"  vs rubric gold ({u[:10]}…): acts {ok['acts'] / ok['n']:.3f}  loc {ok['loc'] / ok['n']:.3f}  "
              f"done {ok['done'] / ok['n']:.3f}")
    if len(names) >= 2:
        a, b = annot[names[0]], annot[names[1]]
        both = sorted(set(a) & set(b))
        acts_a, acts_b = [], []
        for i in both:
            for x, y in zip(a[i].get("acts", []), b[i].get("acts", [])):
                acts_a.append(x)
                acts_b.append(y)
        print(f"items labeled by both: {len(both)}")
        print(f"Cohen's kappa, speech acts: {kappa(acts_a, acts_b):.3f} over {len(acts_a)} messages")
        for q in ("loc", "done"):
            xa, xb = [a[i].get(q, "") for i in both], [b[i].get(q, "") for i in both]
            acc = [variants[item_map[i]].gold.probes[f"q_{q}"].acceptable for i in both]
            same_ok = sum((x in ac) == (y in ac) for x, y, ac in zip(xa, xb, acc)) / len(both)
            print(f"Cohen's kappa, {q}: {kappa(xa, xb):.3f}  (raw agreement {sum(x == y for x, y in zip(xa, xb)) / len(both):.3f}; "
                  f"agreement on correctness {same_ok:.3f} - gold accepts several answers for some probes)")
        dis = [i for i in both if a[i].get("acts") != b[i].get("acts") or a[i].get("loc") != b[i].get("loc")]
        (ROOT / "annotations/disagreements.txt").write_text("\n".join(f"{i}\t{item_map[i]}" for i in dis) + "\n")
        print(f"{len(dis)} disagreements listed in annotations/disagreements.txt for adjudication")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "annotations/export")
