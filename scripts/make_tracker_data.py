"""Training data for the learned belief tracker (ours_learned).

Fresh scenarios from a new seed (ids "t000", ...), excluding any whose configuration matches an evaluation
base; paraphrase families 0-1 only (the test split's families 2-3 and the wording set stay unseen);
both coordination loads. Each scenario is replayed exactly as in `ours_gold` (deterministic observation
updates + gold speech acts through the hand-written rules), and every partner message yields one example:
(belief state before, message) -> the change the rules make. A validation file is built the same way from
the existing DEV bases (families 0-1), so model selection never touches the test split.

    python scripts/make_tracker_data.py --bases 400   # -> data/tracker/{train,val}.jsonl
"""

from __future__ import annotations

import argparse
import copy
import json
import random
from pathlib import Path

from p2f.belief import update as U
from p2f.belief.learned import SYSTEM, delta, serialize_state, user_prompt
from p2f.scenarios.bases import generate_bases
from p2f.scenarios.expand import build_variant, load_jsonl, world_from_base
from p2f.scenarios.gold import VALID_COMBOS
from p2f.scenarios.schema import BaseScenario
from p2f.sim.observe import observe
from p2f.sim.world import Action

ROOT = Path(__file__).resolve().parents[1]
A, B = "A", "B"


def signature(b: BaseScenario) -> tuple:
    return (b.layout.name, b.contested.object, b.contested.source,
            b.contested.target, b.own.object, b.own.target)


def examples_for(base: BaseScenario, variant) -> list[dict]:
    """Replay a variant for the recipient (B) and emit one example per partner message."""
    world = world_from_base(base)
    objects = sorted(base.layout.objects)
    receptacles = [r.name for r in base.layout.receptacles]
    focus = {base.contested.object, base.own.object}
    from p2f.belief.store import BeliefState
    state = BeliefState()
    out, msg_i = [], 0
    for st in variant.prefix:
        ev = world.apply(Action(st.agent, st.verb, tuple(st.args)), force_fail=st.fail, fail_reason=st.fail_reason)
        ob = observe(world, ev, B)
        gold = None
        if st.agent == A and st.verb == "say":
            gold = variant.gold_records[msg_i]
            msg_i += 1
        if ob is None:
            continue
        if ob.seen:
            U.observe(state, ob.step, ob.seen, tracked=focus)
        if ob.held:
            U.hold(state, ob.step, ob.held)
        if ob.message:
            speaker, text = ob.message
            before = serialize_state(state)
            prompt = user_prompt(state, speaker, ob.step, text, objects, receptacles)
            U.apply_message(state, gold, speaker, ob.step, text)
            target = delta(before, state)
            out.append({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt},
                                     {"role": "assistant", "content": json.dumps(target, separators=(",", ":"))}],
                        "meta": {"variant": variant.id, "act": gold.act_type, "load": variant.factors.load,
                                 "family": variant.factors.paraphrase_family}})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bases", type=int, default=400)
    ap.add_argument("--seed", type=int, default=2027)
    ap.add_argument("--out", default=str(ROOT / "data/tracker"))
    args = ap.parse_args()
    evals = load_jsonl(ROOT / "data/scenarios/bases.jsonl", BaseScenario)
    taken = {signature(b) for b in evals}
    fresh = [b for b in generate_bases(args.bases * 2, seed=args.seed) if signature(b) not in taken][: args.bases]
    rng = random.Random(args.seed)
    train = []
    for i, b in enumerate(fresh):
        b = b.model_copy(update={"id": f"t{i:03d}", "split": "dev"})  # schema allows dev|test; never evaluated
        for load in ("low", "high"):
            for combo in VALID_COMBOS:
                train += examples_for(b, build_variant(b, combo, rng.choice((0, 1)), load=load))
    val = []
    for b in (b for b in evals if b.split == "dev"):
        for load in ("low", "high"):
            for combo in VALID_COMBOS:
                val += examples_for(b, build_variant(b, combo, rng.choice((0, 1)), load=load))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng.shuffle(train)
    for name, rows in (("train", train), ("val", val)):
        (out / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    from collections import Counter
    print(f"{len(fresh)} fresh bases (excluded {args.bases * 2 - len(fresh)} or more overlapping/unused); "
          f"train {len(train)} examples, val {len(val)}")
    print("train acts:", dict(Counter(r["meta"]["act"] for r in train)))


if __name__ == "__main__":
    main()
