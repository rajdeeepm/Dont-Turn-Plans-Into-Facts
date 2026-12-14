"""Intrinsic evaluation of belief updates: predicted state change vs. the gold change, per message.

Compares (a) the learned tracker with (b) our prompted parser + hand-written rules (`ours`) on the SAME
messages, from DEV bases only (test bases are never used here): paraphrase families 0-1 (the tracker's
training wordings) and 2-3 (wordings it never saw), both loads.

    python scripts/eval_tracker.py --tracker-url http://127.0.0.1:8040/v1 \
        --parser-url http://127.0.0.1:8041/v1 --parser-model qwen35_9b --out paper/acl/generated/tracker_eval.json
"""

from __future__ import annotations

import argparse
import copy
import json
import random
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from p2f.belief import update as U
from p2f.belief.learned import SYSTEM, apply_delta, delta, serialize_state, user_prompt
from p2f.belief.parser import parse_message
from p2f.belief.store import BeliefState
from p2f.llm.backend import make_llm
from p2f.scenarios.expand import build_variant, load_jsonl, world_from_base
from p2f.scenarios.gold import VALID_COMBOS
from p2f.scenarios.schema import BaseScenario
from p2f.sim.observe import observe
from p2f.sim.world import Action

ROOT = Path(__file__).resolve().parents[1]


def _dev_variants(families: tuple[int, ...], seed: int = 0):
    rng = random.Random(seed)
    for base in (b for b in load_jsonl(ROOT / "data/scenarios/bases.jsonl", BaseScenario) if b.split == "dev"):
        for load in ("low", "high"):
            for combo in VALID_COMBOS:
                yield base, build_variant(base, combo, rng.choice(families), load=load), load


def _file_variants(files: tuple[str, ...]):
    from p2f.scenarios.schema import Variant
    bases = {b.id: b for b in load_jsonl(ROOT / "data/scenarios/bases.jsonl", BaseScenario)}
    for f in files:
        for v in load_jsonl(ROOT / f"data/scenarios/{f}", Variant):
            if v.split == "test":
                yield bases[v.base_id], v, v.factors.load


def items(families: tuple[int, ...] = (), files: tuple[str, ...] = ()) -> list[dict]:
    """One item per partner message: state before (object), message, gold change, scene names."""
    out = []
    for base, v, load in (_file_variants(files) if files else _dev_variants(families)):
        objects, recs = sorted(base.layout.objects), [r.name for r in base.layout.receptacles]
        if True:
            if True:
                world, state, i = world_from_base(base), BeliefState(), 0
                for st in v.prefix:
                    ev = world.apply(Action(st.agent, st.verb, tuple(st.args)), force_fail=st.fail,
                                     fail_reason=st.fail_reason)
                    ob = observe(world, ev, "B")
                    gold = None
                    if st.agent == "A" and st.verb == "say":
                        gold, i = v.gold_records[i], i + 1
                    if ob is None:
                        continue
                    if ob.seen:
                        U.observe(state, ob.step, ob.seen, tracked={base.contested.object, base.own.object})
                    if ob.held:
                        U.hold(state, ob.step, ob.held)
                    if ob.message:
                        speaker, text = ob.message
                        before = copy.deepcopy(state)
                        U.apply_message(state, gold, speaker, ob.step, text)
                        out.append({"before": before, "speaker": speaker, "step": ob.step, "text": text,
                                    "gold": delta(serialize_state(before), state), "act": gold.act_type,
                                    "objects": objects, "recs": recs, "load": load})
    return out


def canon(d: dict) -> str:
    d = {"world": sorted(d.get("world") or [], key=lambda w: str(w.get("object"))),
         "new_record": d.get("new_record"),
         "record_updates": sorted(d.get("record_updates") or [], key=lambda u: str(u.get("id")))}
    return json.dumps(d, sort_keys=True)


def predict_learned(client, model: str, it: dict) -> dict:
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": user_prompt(it["before"], it["speaker"], it["step"], it["text"],
                                                    it["objects"], it["recs"])}]
    r = client.chat.completions.create(model=model, messages=msgs, temperature=0, max_tokens=400, seed=0,
                                       extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    try:
        d = json.loads(r.choices[0].message.content)
    except Exception:
        return {"_invalid": True}
    # normalize through the same application step the agent uses (drops unknown names, as in use)
    s = copy.deepcopy(it["before"])
    apply_delta(s, d, it["speaker"], it["step"], it["text"], it["objects"], it["recs"])
    return delta(serialize_state(it["before"]), s)


def predict_rules(parser_llm, it: dict) -> dict:
    prev = [r.text for r in it["before"].partner if r.speaker == it["speaker"]]
    rec = parse_message(parser_llm, it["text"], it["speaker"], prev, it["objects"], it["recs"])
    s = copy.deepcopy(it["before"])
    U.apply_message(s, rec, it["speaker"], it["step"], it["text"])
    return delta(serialize_state(it["before"]), s)


def score(rows: list[dict]) -> dict:
    agg = defaultdict(lambda: defaultdict(list))
    for r in rows:
        for key in ("all", r["act"]):
            g, p = r["gold"], r["pred"]
            agg[key]["exact"].append(canon(g) == canon(p))
            agg[key]["record"].append((g.get("new_record") or {}).get("kind") == (p.get("new_record") or {}).get("kind")
                                      and canon({"new_record": g.get("new_record")}) == canon({"new_record": p.get("new_record")}))
            agg[key]["world"].append(canon({"world": g.get("world")}) == canon({"world": p.get("world")}))
            agg[key]["updates"].append(canon({"record_updates": g.get("record_updates")}) ==
                                       canon({"record_updates": p.get("record_updates")}))
    return {k: {m: round(sum(v) / len(v), 4) for m, v in d.items()} | {"n": len(d["exact"])} for k, d in agg.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracker-url", required=True)
    ap.add_argument("--tracker-model", default="tracker")
    ap.add_argument("--parser-url", default="")
    ap.add_argument("--parser-model", default="qwen35_9b")
    ap.add_argument("--cache", default="../cache")
    ap.add_argument("--workers", type=int, default=64)
    ap.add_argument("--out", default=str(ROOT / "paper/acl/generated/tracker_eval.json"))
    args = ap.parse_args()
    from openai import OpenAI
    client = OpenAI(base_url=args.tracker_url, api_key="EMPTY", timeout=300)
    parser = make_llm(args.parser_model, args.parser_url, args.cache) if args.parser_url else None
    res = {}
    sets = (("dev_seen_wording", dict(families=(0, 1))), ("dev_unseen_wording", dict(families=(2, 3))),
            ("test_templates", dict(files=("variants.jsonl", "variants_high.jsonl"))),
            ("test_natural", dict(files=("variants_natural.jsonl", "variants_natural_high.jsonl"))))
    for name, kw in sets:
        its = items(**kw)
        for method in ("learned", "rules") if parser else ("learned",):
            fn = (lambda it: predict_learned(client, args.tracker_model, it)) if method == "learned" \
                else (lambda it: predict_rules(parser, it))
            with ThreadPoolExecutor(args.workers) as ex:
                preds = list(ex.map(fn, its))
            rows = [dict(gold=it["gold"], pred=p, act=it["act"]) for it, p in zip(its, preds)]
            res[f"{name}/{method}"] = score(rows)
            print(name, method, json.dumps(res[f"{name}/{method}"]["all"]))
    Path(args.out).write_text(json.dumps(res, indent=1))
    print("wrote", args.out)


if __name__ == "__main__":
    main()
