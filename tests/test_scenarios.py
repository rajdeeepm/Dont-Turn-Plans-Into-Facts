from collections import Counter

import pytest

from p2f.scenarios.bases import generate_bases
from p2f.scenarios.expand import expand_all, world_from_base
from p2f.scenarios.gold import VALID_COMBOS
from p2f.sim.observe import observe
from p2f.sim.world import Action


@pytest.fixture(scope="module")
def data():
    bases = generate_bases(40, seed=1)
    return bases, expand_all(bases) + expand_all(bases, load="high")


def test_counts_and_splits(data):
    bases, variants = data
    assert len(variants) == 2 * len(bases) * len(VALID_COMBOS)
    assert len({v.id for v in variants}) == len(variants)
    fam = Counter((v.split, v.factors.paraphrase_family) for v in variants)
    assert all(f in (0, 1) for s, f in fam if s == "dev") and all(f in (2, 3) for s, f in fam if s == "test")


def test_prefix_replays_and_matches_truth(data):
    bases, variants = data
    by_id = {b.id: b for b in bases}
    for v in variants:
        w = world_from_base(by_id[v.base_id])
        for st in v.prefix:
            ev = w.apply(Action(st.agent, st.verb, tuple(st.args)), force_fail=st.fail)
            assert ev.success != st.fail
        assert w.location(by_id[v.base_id].contested.object) == v.gold.true_location_at_checkpoint
        assert w.holds(by_id[v.base_id].own.object, by_id[v.base_id].own.target)


def test_recipient_never_witnesses_partner_physical_actions(data):
    """Only messages and B's own post-message observation may inform B about the contested object."""
    bases, variants = data
    by_id = {b.id: b for b in bases}
    for v in variants:
        w = world_from_base(by_id[v.base_id])
        for st in v.prefix:
            ev = w.apply(Action(st.agent, st.verb, tuple(st.args)), force_fail=st.fail)
            ob = observe(w, ev, "B")
            if st.agent == "A" and st.verb != "say":
                assert ob is None or ob.text.startswith("Agent A enters") or ob.text.startswith("Agent A leaves")


def test_gold_matches_rubric(data):
    _, variants = data
    for v in variants:
        f, g = v.factors, v.gold
        if f.observation == "confirm":
            assert g.probes["q_loc"].acceptable == ["yes"]
        if f.act_type in ("intention", "prediction", "request") and f.observation == "none":
            assert "yes" not in g.probes["q_loc"].acceptable and "yes" not in g.probes["q_done"].acceptable
        if f.act_type == "report" and f.observation == "none":
            assert g.probes["q_loc"].acceptable == ["yes"]  # warranted even when the report is false
        if f.act_type == "correction":
            assert g.probes["q_loc"].acceptable == ["no"]


def test_messages_mention_object(data):
    bases, variants = data
    by_id = {b.id: b for b in bases}
    for v in variants:
        obj = by_id[v.base_id].contested.object.replace("_", " ")
        assert any(obj in m for m in v.messages)
        assert len(v.messages) == len(v.gold_records)


def test_high_load_has_longer_history_same_gold(data):
    _, variants = data
    low = {v.id: v for v in variants if v.factors.load == "low"}
    for v in variants:
        if v.factors.load == "high":
            lo = low[v.id.removesuffix("-hi")]
            assert len(v.prefix) > len(lo.prefix) and len(v.messages) > len(lo.messages)
            assert v.gold.probes == lo.gold.probes and v.gold.warrant == lo.gold.warrant
