"""The learned tracker's target representation is lossless: applying the derived change to the state
before a message reproduces exactly what the hand-written rules produce (for every act type)."""

import copy

from p2f.belief import update as U
from p2f.belief.learned import apply_delta, delta, serialize_state
from p2f.belief.store import BeliefState
from p2f.scenarios.bases import generate_bases
from p2f.scenarios.expand import build_variant, world_from_base
from p2f.scenarios.gold import VALID_COMBOS
from p2f.sim.observe import observe
from p2f.sim.world import Action


def test_delta_roundtrip_matches_rules():
    acts = set()
    for base in generate_bases(3, seed=11):
        objects = sorted(base.layout.objects)
        recs = [r.name for r in base.layout.receptacles]
        for load in ("low", "high"):
            for combo in VALID_COMBOS:
                v = build_variant(base, combo, 0, load=load)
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
                        d = delta(serialize_state(before), state)
                        apply_delta(before, d, speaker, ob.step, text, objects, recs)
                        assert serialize_state(before) == serialize_state(state), (v.id, text, d)
                        acts.add(gold.act_type)
    assert acts == {"report", "intention", "prediction", "request", "inference", "correction"}


def test_ours_learned_condition_uses_tracker_and_typed_summary():
    from p2f.eval.episode import replay_prefix
    from p2f.llm.backend import ScriptedLLM
    base = generate_bases(2, seed=3)[0]
    v = build_variant(base, ("intention", None, "never", "none"), 0)
    tags = []

    def tracker(messages, schema, tag):
        tags.append(tag)
        return {"world": [], "new_record": {"kind": "intention", "object": base.contested.object.replace("_", " "),
                                            "location": base.contested.target.replace("_", " "),
                                            "status": "pending"}, "record_updates": []}
    cp = replay_prefix(base, v, "ours_learned", ScriptedLLM(lambda m, s, t: {}), parser_llm=ScriptedLLM(tracker))
    assert tags and set(tags) == {"track"}
    ctx = cp.agent.context()
    assert "Partner commitments NOT yet reported done" in ctx and "intends" in ctx
