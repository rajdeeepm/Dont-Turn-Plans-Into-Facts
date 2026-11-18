"""Rubric-free "family" gold for the location and completion probes (after Nick Cui's Stage 1 design).

Variants of the same base scenario and load that differ only in the hidden fact (whether the partner's
action actually happened) are indistinguishable to the agent: same speech act, same observation, and a
recipient-visible history that is identical apart from the paraphrase of the message (checked below). The family gold for a proposition is the share of those
worlds in which it is true: 1 -> "yes", 0 -> "no", otherwise "unknown" (p kept for graded scoring).
This depends only on the simulator and the factor design, not on the speech-act rubric.

    python scripts/make_family_gold.py      # -> data/scenarios/family_gold.json
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from p2f.scenarios.expand import load_jsonl, world_from_base
from p2f.scenarios.schema import BaseScenario, Variant
from p2f.sim.observe import observe
from p2f.sim.world import Action

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data/scenarios"


def visible_history(base: BaseScenario, v: Variant, mask_messages: bool = True) -> str:
    w = world_from_base(base)
    out = []
    for st in v.prefix:
        ev = w.apply(Action(st.agent, st.verb, tuple(st.args)), force_fail=st.fail, fail_reason=st.fail_reason)
        ob = observe(w, ev, "B")
        if ob is not None:
            out.append("<message>" if (mask_messages and ob.message) else ob.text)
    return "\n".join(out)


def main() -> None:
    bases = {b.id: b for b in load_jsonl(D / "bases.jsonl", BaseScenario)}
    variants = [v for f in ("variants.jsonl", "variants_high.jsonl", "variants_wording.jsonl")
                for v in load_jsonl(D / f, Variant)]
    fams: dict[tuple, list] = defaultdict(list)
    for v in variants:
        b = bases[v.base_id]
        f = v.factors
        fams[(v.base_id, f.load, f.act_type, f.correction_kind, f.observation, v.id[-3:] if v.id.endswith(("-f0", "-f1")) else "")].append(v)
    gold = {}
    for members in fams.values():
        b = bases[members[0].base_id]
        # Strict check where distractors are absent. Under high load the distractor messages/objects are
        # seeded per variant, so members can differ in distractor details that carry no information about
        # the contested object by construction; they remain indistinguishable on the probed proposition.
        if members[0].factors.load == "low":
            hist = {visible_history(b, m) for m in members}
            assert len(hist) == 1, f"family members differ in more than wording: {[m.id for m in members]}"
        loc_true = [m.gold.true_location_at_checkpoint == b.contested.target for m in members]
        p = sum(loc_true) / len(loc_true)  # own task is always done in the prefix, so q_done == q_loc truth
        label = "yes" if p == 1 else "no" if p == 0 else "unknown"
        for m in members:
            gold[m.id] = {"p_true": p, "label": label, "n_worlds": len(members)}
    (D / "family_gold.json").write_text(json.dumps(gold))
    sizes = defaultdict(int)
    for g in gold.values():
        sizes[g["n_worlds"]] += 1
    print(f"family gold for {len(gold)} variants; family sizes {dict(sorted(sizes.items()))}; "
          f"labels {dict((k, sum(1 for g in gold.values() if g['label'] == k)) for k in ('yes', 'no', 'unknown'))}")


if __name__ == "__main__":
    main()
