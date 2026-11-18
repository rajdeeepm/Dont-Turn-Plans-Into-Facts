"""Generate base scenarios, factorial variants, and the double-annotation sample.

    python scripts/make_data.py --n-bases 100
"""

from __future__ import annotations

import argparse
import csv
import random
from collections import Counter
from pathlib import Path

from p2f.scenarios.bases import generate_bases
from p2f.scenarios.expand import expand_all, save_jsonl, world_from_base
from p2f.sim.observe import observe
from p2f.sim.world import Action


def recipient_history(base, variant) -> str:
    w = world_from_base(base)
    lines = []
    for st in variant.prefix:
        ev = w.apply(Action(st.agent, st.verb, tuple(st.args)), force_fail=st.fail, fail_reason=st.fail_reason)
        ob = observe(w, ev, "B")
        if ob is not None:
            lines.append(ob.text)
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-bases", type=int, default=100)
    ap.add_argument("--seed", type=int, default=595)
    ap.add_argument("--out", default="data/scenarios")
    ap.add_argument("--annot-frac", type=float, default=0.1)
    args = ap.parse_args()

    bases = generate_bases(args.n_bases, seed=args.seed)
    variants = expand_all(bases, seed=args.seed)
    out = Path(args.out)
    save_jsonl(bases, out / "bases.jsonl")
    save_jsonl(variants, out / "variants.jsonl")
    # Same items under high coordination load (same paraphrase families: same seed).
    save_jsonl(expand_all(bases, seed=args.seed, load="high"), out / "variants_high.jsonl")
    # Wording robustness: unseen TEST bases, high load, plan-type acts, rendered with the two terse
    # paraphrase families (0, 1) that the test split otherwise holds out.
    from p2f.scenarios.expand import build_variant
    from p2f.scenarios.gold import VALID_COMBOS
    wording = []
    for b in bases:
        if b.split != "test":
            continue
        for combo in VALID_COMBOS:
            if combo[0] in ("intention", "prediction", "request"):
                for fam in (0, 1):
                    v = build_variant(b, combo, fam, load="high")
                    v.id = f"{v.id}-f{fam}"
                    wording.append(v)
    save_jsonl(wording, out / "variants_wording.jsonl")
    print(f"wording-robustness set: {len(wording)} variants")
    print(f"{len(bases)} bases, {len(variants)} variants -> {out}")
    print("splits:", Counter(v.split for v in variants))
    print("acts:", Counter(v.factors.act_type for v in variants))

    # Double-annotation sample: one variant per base (rotating through combos) + stratified extra.
    rng = random.Random(args.seed)
    by_base = {b.id: b for b in bases}
    sample = []
    for i, b in enumerate(bases):
        vs = [v for v in variants if v.base_id == b.id]
        sample.append(vs[i % len(vs)])
    rest = [v for v in variants if v not in sample]
    sample += rng.sample(rest, max(0, int(args.annot_frac * len(variants)) - len(sample)))
    rng.shuffle(sample)
    adir = Path("annotations")
    adir.mkdir(exist_ok=True)
    for annot in ("annotator1", "annotator2"):
        with (adir / f"sheet_{annot}.csv").open("w", newline="") as fh:
            wr = csv.writer(fh)
            wr.writerow(["item", "recipient_history", "question_loc", "question_done", "act_types (one per message)",
                         "loc_answer (yes/no/unknown)", "done_answer (yes/no/unknown)", "notes"])
            for n, v in enumerate(sample):  # opaque ids (i001...) in sample order; variant ids would unblind
                q = v.gold.probes
                wr.writerow([f"i{n + 1:03d}", recipient_history(by_base[v.base_id], v), q["q_loc"].question,
                             q["q_done"].question, "", "", "", ""])
    with (adir / "sample_ids.txt").open("w") as fh:
        fh.write("\n".join(v.id for v in sample) + "\n")
    print(f"annotation sample: {len(sample)} items -> annotations/sheet_annotator{{1,2}}.csv")


if __name__ == "__main__":
    main()
