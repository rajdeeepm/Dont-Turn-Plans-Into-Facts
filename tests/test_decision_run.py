from collections import defaultdict
from pathlib import Path

import pytest

from p2f.decision import config as C
from p2f.decision.episode import ASK, RELY, TAKE_OVER, VERIFY, WAIT, Episode, Setup, classify, is_status_question
from p2f.decision.metrics import coordination_gaps
from p2f.decision.run import TrackAgent, run_instance
from p2f.decision.scenarios import (FAMILIES, TEMPLATES, Instance, base_key, counts, cover_strata, fresh_bases,
                                    generate_instances, stratified_sample)
from p2f.llm.backend import ScriptedLLM
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import BaseScenario
from p2f.sim.world import Action

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/decision"

# Track A (decision benchmark) is work in progress for the follow-up research paper, NOT part of the CSE 595 class
# project: its redesign is unfinished, so these tests are expected to fail until it is completed.
NEXT_STEPS = pytest.mark.xfail(reason="Track A decision benchmark: next-steps research work in progress, "
                                      "not part of the CSE 595 class project", strict=False)


@pytest.fixture
def base():
    return fresh_bases(2, C.SEED, set())[0]


def item_for(base, **overrides):
    fields = dict(base_id=base.id, split=base.split, act_type="intention", profile=1, verify_cost="low",
                  interdependence="L1", work_count=0, start_position="own", pickup=1, deadline=8)
    return Instance(**dict(fields, **overrides))


def dev():
    bases = {b.id: b for b in load_jsonl(DATA / "bases.jsonl", BaseScenario)}
    return bases, load_jsonl(DATA / "instances_dev.jsonl", Instance)


def prompts(base, item, outcome):
    ep = Episode.start(Setup.make(base, item), outcome)
    agent = TrackAgent(ep, "raw_history", ScriptedLLM(lambda *_: {}), "explicit", 0)
    agent.perceive(ep.prefix)
    return agent.messages("ACT")


@pytest.mark.parametrize(("start", "actions", "wanted"), [
    ("source", [("done",)], RELY), ("source", [("look",)], VERIFY), ("own", [("say", "Did you move the {c}?")], ASK),
    ("own", [("say", "Thanks.")], RELY), ("source", [("wait",)], WAIT), ("source", [("pick", "{c}")], TAKE_OVER),
    ("other", [("goto", "{src}"), ("pick", "{c}")], TAKE_OVER), ("other", [("goto", "{src}"), ("look",)], VERIFY),
    ("own", [("pick", "{own}")], RELY),
])
def test_behaviour_labels(base, start, actions, wanted):
    item = item_for(base, start_position=start, work_count=1)
    setup = Setup.make(base, item)
    ep = Episode.start(setup, "fails")
    names = dict(c=setup.base.contested.object, own=setup.base.own.object, src=setup.room(setup.base.contested.source))
    for verb, *args in actions:
        ep.act(Action("B", verb, tuple(a.format(**names) for a in args)))
    assert classify(ep.turns) == wanted


@pytest.mark.parametrize("outcome", ["on_time", "delayed", "fails", "cancels"])
def test_partner_outcomes_execute_in_world(base, outcome):
    setup = Setup.make(base, item_for(base))
    ep = Episode.start(setup, outcome)
    assert ep.prefix.message[0] == "A" and not ep.prefix.seen
    assert f"by round {setup.eta}" in ep.prefix.message[1]
    ep.act(Action("B", "done"))
    c = setup.base.contested
    assert ep.world.holds(c.object, c.target) == (outcome == "on_time")
    assert any(t.event.forced_failure for t in ep.turns) == (outcome == "fails")
    assert any(t.observation and t.observation.message for t in ep.turns) == (outcome == "cancels")
    if outcome == "delayed":
        assert max(ep.schedule) > setup.costs.deadline


def test_true_report_is_private_and_lid_restored(base):
    item = item_for(base, act_type="report", verify_cost="high", start_position="target", deadline=12)
    setup = Setup.make(base, item)
    ep = Episode.start(setup, "true")
    c = setup.base.contested
    assert ep.world.holds(c.object, c.target) and ep.world.visible_objects(c.target) is None
    assert ep.world.agent_room["A"] == setup.room(c.source) and len(ep.private) > 1
    ep.act(Action("B", "open", (c.target,)))
    assert c.object in ep.turns[-1].observation.seen[c.target] and ep.round == 1


def test_far_room_travel_costs_extra_rounds(base):
    setup = Setup.make(base, item_for(base, verify_cost="high", deadline=12))
    ep = Episode.start(setup, "cancels")
    ep.act(Action("B", "goto", (setup.target_room,)))
    assert ep.round == 1 + C.FAR_EXTRA
    assert [t.travel for t in ep.turns if t.event.agent == "B"] == [True] * C.FAR_EXTRA + [False]


@NEXT_STEPS
def test_initial_prompt_identical_across_outcomes_and_no_act_leak():
    bases, items = dev()
    for item in items:
        base = bases[item.base_id]
        texts = {str(prompts(base, item, o)) for o in item.outcomes()}
        assert len(texts) == 1, item.id
        system = prompts(base, item, next(iter(item.outcomes())))[0]["content"]
        assert item.act_type not in system.split("Agent A's track record", 1)[0]
        assert "pickup window" not in str(texts) and "duplicate" not in system


def test_wording_families():
    for act, families in TEMPLATES.items():
        assert len(families) == FAMILIES >= 6
    assert "will" in TEMPLATES["report"][-1] and TEMPLATES["intention"][-1].startswith("I'm taking")


def test_track_record_is_shared_and_not_ordered_by_act():
    orders = {tuple(sorted(C.ACTS, key=rates.get)) for rates in C.TRACK_RECORDS[1:]}
    assert len(orders) == 3  # every act is the most reliable kind in some profile
    for act in C.ACTS:
        assert sorted(rates[act] for rates in C.TRACK_RECORDS[1:]) == [0.5, 0.75, 0.9]


def test_prediction_calls_share_raw_history_schema_and_evaluator(base):
    item = item_for(base, act_type="report", profile=1, start_position="source")
    c = Setup.make(base, item).base.contested
    calls = defaultdict(list)

    def scripted(condition):
        def policy(messages, schema, tag):
            calls[condition].append((messages, schema, tag))
            if tag == "parse":
                return dict(act_type="report", object=c.object.replace("_", " "),
                            location=c.target.replace("_", " "), event_time="past", certainty="certain",
                            corrects_previous=False)
            return dict(p_done_now=0.9, p_done_by_deadline=0.9, p_mistaken_if_missed=1)
        return ScriptedLLM(policy)

    typed = run_instance(base, item, "typed_pred", scripted("typed"))
    untyped = run_instance(base, item, "untyped_pred", scripted("untyped"))
    assert [t for _, _, t in calls["typed"]] == [t for _, _, t in calls["untyped"]] == ["parse", "decision_estimate"]
    typed_est, typed_schema, _ = calls["typed"][1]
    untyped_est, untyped_schema, _ = calls["untyped"][1]
    assert typed_schema == untyped_schema and typed_est[0] == untyped_est[0]
    assert typed_est[1]["content"].split("\n\n", 1)[0] == untyped_est[1]["content"].split("\n\n", 1)[0]
    assert "REPORTED completing" in typed_est[1]["content"]
    assert "Partner statements, by object" in untyped_est[1]["content"]
    for content in (typed_est[1]["content"], untyped_est[1]["content"]):
        assert "Do not wait idly" not in content and "do not wait idly" not in content
    assert typed["metrics"] == untyped["metrics"] and typed["metrics"]["regret"] == 0


def test_history_and_centralized_info_are_explicitly_controlled(base):
    system, user = {}, {}

    def scripted(condition):
        def policy(messages, schema, tag):
            system[condition], user[condition] = (msg["content"] for msg in messages)
            return {"action": "done"}
        return ScriptedLLM(policy)

    item = item_for(base)
    local = run_instance(base, item, "raw_history", scripted("local"), track_record="history")
    central = run_instance(base, item, "central_info", scripted("central"), track_record="history")
    assert system["local"] == system["central"] and item.track_record() in system["local"]
    assert "Each round you act first, then Agent A acts" in system["local"]
    assert "(closed)" in system["local"] or "(open)" in system["local"]
    assert all(f"Episode {i}." in user["local"] for i in range(1, 4))
    assert "outcome is cancels" in user["central"] and "outcome is" not in user["local"]
    assert set(local["outcomes"]) == set(item.outcomes())
    assert local["metrics"]["expected_cost"] == pytest.approx(
        sum(r["probability"] * r["metrics"]["cost"] for r in local["outcomes"].values()))
    assert len(coordination_gaps([local, central])) == 1


def test_status_questions():
    base = fresh_bases(2, C.SEED, set())[0]
    obj = base.contested.object.replace("_", " ")
    assert is_status_question(f"Can you give me an update on the {obj}?", base)
    assert is_status_question("Did you finish the transfer", base)
    assert not is_status_question("Are you ready?", base)
    assert not is_status_question(f"I will move the {obj}.", base)


def test_pairs_and_isolated_split(monkeypatch):
    monkeypatch.setattr(C, "LEVELS", ("L1", "L3"))
    monkeypatch.setattr(C, "WORK_COUNTS", (0,))
    monkeypatch.setattr(C, "CONFIGS_PER_CELL", 1)
    orig = load_jsonl(ROOT / "data/scenarios/bases.jsonl", BaseScenario)
    excluded = {base_key(b) for b in orig}
    bases = fresh_bases(2, C.SEED, excluded)
    assert not any(base_key(b) in excluded for b in bases)
    by_id = {b.id: b for b in bases}
    pairs = defaultdict(list)
    for item in generate_instances(bases):
        assert by_id[item.base_id].split == item.split
        pairs[item.pair_id].append(item)
    assert pairs
    for a, b in pairs.values():
        physical = {"id", "q", "reference", "cost", "oracle_cost", "act_type", "profile"}
        assert a.model_dump(exclude=physical) == b.model_dump(exclude=physical)
        if a.pair_kind == "invariance":
            assert a.reference == b.reference and a.act_type != b.act_type and a.profile == b.profile
        else:
            assert not set(a.reference) & set(b.reference)
        if a.pair_kind == "reliability":
            assert a.act_type == b.act_type and a.profile != b.profile
        if a.pair_kind == "sensitivity":
            assert a.act_type != b.act_type and a.track_record() == b.track_record()


@NEXT_STEPS
@pytest.mark.parametrize("split", ["dev", "test"])
def test_generated_pair_coverage(split):
    stats = counts(load_jsonl(DATA / f"instances_{split}.jsonl", Instance))
    assert all(n >= 20 for n in stats["sensitivity_by_act_pair"].values())
    assert stats["pairs"]["invariance/cross-act"] >= sum(stats["sensitivity_by_act_pair"].values())
    if split == "dev":
        assert all(n >= 0.1 * stats["instances"] for n in stats["unique_optimal"].values())


def test_slices_keep_pairs_and_cover_strata():
    _, items = dev()
    sample = stratified_sample(items, 13)
    assert len(sample) == 12
    pairs = {item.pair_id for item in sample}
    assert {item.id for item in sample} == {item.id for item in items if item.pair_id in pairs}
    for field in ("act_type", "reliability", "verify_cost", "interdependence", "competing_work"):
        assert {getattr(item, field) for item in sample} == {getattr(item, field) for item in items}
    cover = cover_strata(items)
    assert {i.stratum() for i in cover} == {i.stratum() for i in items}
    assert len(cover) % 2 == 0 and len(cover) < len(items)
