import importlib.util
from pathlib import Path

import pytest

from p2f.decision import config as C
from p2f.decision.episode import ASK, RELY, TAKE_OVER, VERIFY, WAIT, Episode, Setup
from p2f.decision.macro import MacroSolver
from p2f.decision.run import FORCED, run_instance
from p2f.decision.scenarios import Instance, fresh_bases
from p2f.decision.solver import Estimate, Solver, estimate_prior
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import BaseScenario
from p2f.sim.world import Action

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def base():
    return fresh_bases(2, C.SEED, set())[0]


def instance(base, **overrides):
    fields = dict(base_id=base.id, split=base.split, act_type="report", profile=1, verify_cost="low",
                  interdependence="L1", work_count=0, start_position="source", pickup=1, deadline=3)
    return Instance(**dict(fields, **overrides))


def brute_force():
    spec = importlib.util.spec_from_file_location("brute_force", ROOT / "scripts/decision/brute_force.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_hand_calculation_report_in_source_room(base):
    # Report, p = 0.9, B starts beside the source and the (surface) target, nothing else to do, 3 rounds.
    # rely: stop now, 0.1 x 27. take over: try the pickup (fails if done: 1 round; else pick + place: 2).
    # verify: look (1), then pick + place if missing. ask and wait learn nothing, then take over.
    ref = Solver(base, instance(base)).reference()
    assert ref.q == pytest.approx({RELY: 2.7, VERIFY: 0.9 + 0.1 * 3, ASK: 1 + 1.1, TAKE_OVER: 1.1, WAIT: 1 + 1.1})
    assert ref.optimal == (TAKE_OVER,) and ref.cost == pytest.approx(1.1)
    assert ref.oracle_cost == pytest.approx(0.1 * 2)


@pytest.mark.parametrize("act", ["report", "intention", "prediction"])
def test_reliable_partner_rewards_relying(base, act):
    ref = Solver(base, instance(base, act_type=act, profile=0, deadline=8)).reference()
    assert ref.optimal == (RELY,) and ref.cost == 0
    assert min(ref.q[VERIFY], ref.q[TAKE_OVER]) >= 1


def test_certain_mistake_is_repaired(base):
    item = instance(base, profile=2, deadline=5)  # report reliability 0.5
    ref = Solver(base, item).reference()
    assert ref.q[RELY] == pytest.approx(0.5 * C.DEFAULT.failure)
    assert ref.cost < 3


def test_classes_partition_policies_and_beat_macros(base):
    for item in (instance(base, verify_cost="high", interdependence="L2", work_count=1, start_position="own",
                          deadline=14, act_type="intention"),
                 instance(base, interdependence="L3", deadline=7, act_type="prediction", profile=3)):
        solver = Solver(base, item)
        ref = solver.reference()
        assert ref.cost == pytest.approx(min(ref.q.values()))
        assert ref.oracle_cost <= ref.cost + 1e-9
        assert min(MacroSolver(solver).reference().values()) >= ref.cost - 1e-9


@pytest.mark.parametrize("overrides", [
    dict(), dict(act_type="intention", start_position="own"), dict(act_type="prediction", interdependence="L3",
                                                                    deadline=4, profile=3),
    dict(act_type="intention", interdependence="L2", work_count=1, deadline=4, start_position="target"),
])
def test_dp_matches_unrestricted_brute_force(base, overrides):
    item = instance(base, **overrides)
    setup = Setup.make(base, item)
    belief = [(p, Episode.start(setup, o)) for o, p in item.outcomes().items()]
    solver = Solver(base, item)
    assert brute_force().value(belief, {}) == pytest.approx(solver.best(solver.initial)[0], abs=1e-9)


def test_stub_rollouts_realize_class_values(base):
    item = instance(base, act_type="intention", start_position="own", deadline=6, profile=3)
    solver = Solver(base, item)
    ref = solver.reference()
    for name, cls in FORCED.items():
        row = run_instance(base, item, name, solver=solver)
        assert row["metrics"]["expected_cost"] == pytest.approx(ref.q[cls])
        assert row["metrics"]["regret"] == pytest.approx(ref.q[cls] - ref.cost)
    assert run_instance(base, item, "solver_optimal", solver=solver)["metrics"]["regret"] == 0
    assert run_instance(base, item, "oracle", solver=solver)["metrics"]["expected_cost"] == pytest.approx(
        ref.oracle_cost)


def test_no_duplicate_penalty_after_true_report(base):
    setup = Setup.make(base, instance(base))
    ep = Episode.start(setup, "true")
    c = setup.base.contested
    turn = ep.act(Action("B", "pick", (c.object, c.source)))
    assert not turn.event.success and ep.cost == 1 + 0  # only the step; the goal is already met
    assert ep.success


def test_pick_failure_does_not_reveal_out_of_sight_partner(base):
    setup = Setup.make(base, instance(base, act_type="intention", verify_cost="high", start_position="own",
                                      deadline=12))
    ep = Episode.start(setup, "on_time")
    c = setup.base.contested
    ep.act(Action("B", "wait"))  # A picks up the object in round 1
    assert ep.world.holding["A"] == c.object
    turn = ep.act(Action("B", "pick", (c.object,)))
    assert turn.observation.text.endswith(f"the {c.object.replace('_', ' ')} is not here.")


def test_status_reply_states_timing_and_pauses_partner(base):
    item = instance(base, act_type="intention", verify_cost="high", start_position="own", deadline=12, pickup=2)
    setup = Setup.make(base, item)
    for outcome, status in (("on_time", "I'm on it."), ("delayed", "I'm running late."),
                            ("fails", "I couldn't do it."), ("cancels", "I can't move")):
        ep = Episode.start(setup, outcome)
        ep.act(Action("B", "say", (f"Did you move the {setup.base.contested.object}?",)))
        reply = ep.turns[-1].observation.message[1]
        assert reply.startswith(status) and ep.partner_round == 0
        if outcome == "on_time":
            assert reply.endswith(f"by round {setup.eta + 1}.")
            while not ep.a_completed:
                ep.act(Action("B", "wait"))
            assert ep.round == setup.eta + 1


def test_evaluator_uses_public_timing_not_act_label(base):
    item = instance(base, act_type="prediction", pickup=3, deadline=9, verify_cost="high", start_position="own")
    estimate = Estimate(0.0, 0.75, 0.0)
    solver = Solver(base, item, estimate=estimate)
    assert solver.setup.item.pickup == 3  # recovered from "by round r" in the message
    report = Solver(base, item.model_copy(update={"act_type": "report"}), estimate=estimate)
    assert report.setup.item.pickup == 1  # a report names no round


def test_true_prediction_has_zero_regret_on_dev_sample():
    path = ROOT / "data/decision"
    bases = {b.id: b for b in load_jsonl(path / "bases.jsonl", BaseScenario)}
    for item in load_jsonl(path / "instances_dev.jsonl", Instance)[::12]:
        estimate = Estimate.from_instance(item)
        assert {k: p for k, p in estimate_prior(estimate).items() if p} == pytest.approx(item.outcomes())
        row = run_instance(bases[item.base_id], item, "true_pred")
        assert row["metrics"]["regret"] == pytest.approx(0, abs=1e-9), item.id
