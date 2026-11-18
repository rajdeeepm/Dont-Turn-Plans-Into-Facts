"""Build the blind double-annotation page (annotations/annotate.html) from the annotation sample.

    python scripts/make_annotation_page.py

Items show only what the recipient (Agent B) saw and heard; no factors or gold labels are embedded.
Labels are stored by the page in the artifact's shared database (labels/<annotator>/items/<item>).
"""

from __future__ import annotations

import json
from pathlib import Path

from p2f.scenarios.expand import load_jsonl, world_from_base
from p2f.scenarios.schema import BaseScenario, Variant
from p2f.sim.observe import observe
from p2f.sim.world import Action

ROOT = Path(__file__).resolve().parents[1]


def history(base, variant) -> list[dict]:
    w = world_from_base(base)
    out = []
    for st in variant.prefix:
        ev = w.apply(Action(st.agent, st.verb, tuple(st.args)), force_fail=st.fail, fail_reason=st.fail_reason)
        ob = observe(w, ev, "B")
        if ob is not None:
            out.append({"t": ob.text, "m": 1 if ob.message else 0})
    return out


def main() -> None:
    bases = {b.id: b for b in load_jsonl(ROOT / "data/scenarios/bases.jsonl", BaseScenario)}
    variants = {v.id: v for v in load_jsonl(ROOT / "data/scenarios/variants.jsonl", Variant)}
    ids = [x.strip() for x in (ROOT / "annotations/sample_ids.txt").read_text().splitlines() if x.strip()]
    items, mapping = [], {}
    for n, vid in enumerate(ids):
        v = variants[vid]
        h = history(bases[v.base_id], v)
        # Opaque ids only: variant ids encode the condition and would unblind annotators.
        items.append({"id": f"i{n + 1:03d}", "h": h, "ql": v.gold.probes["q_loc"].question,
                      "qd": v.gold.probes["q_done"].question, "k": sum(x["m"] for x in h)})
        mapping[f"i{n + 1:03d}"] = vid
    tmpl = (ROOT / "annotations/annotate_template.html").read_text()
    page = tmpl.replace("/*__ITEMS__*/[]", json.dumps(items, separators=(",", ":")))
    (ROOT / "annotations/annotate.html").write_text(page)
    (ROOT / "annotations/item_map.json").write_text(json.dumps(mapping, indent=0))
    print(f"wrote annotations/annotate.html with {len(items)} items ({len(page) / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
