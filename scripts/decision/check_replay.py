"""Check dev reference class values against independently scored World event replays of the stub policies."""

from fractions import Fraction
from pathlib import Path

from p2f.decision.episode import Episode
from p2f.decision.metrics import summarize_rows, table
from p2f.decision.run import FORCED, STUBS, run_instance
from p2f.decision.scenarios import Instance
from p2f.decision.solver import Particle, Solver
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import BaseScenario
from p2f.sim.world import World

ROOT = Path(__file__).resolve().parents[2]


def replay_cost(world: World, ep: Episode) -> Fraction:
    """Re-apply every logged event to a copy of the initial World and score it from scratch."""
    setup = ep.setup
    c = setup.base.contested
    staged = False
    steps = 0
    for turn in ep.turns:
        action = turn.event.action
        staged_now = action.agent == "B" and action.verb == "pick" and action.args[0] == c.object \
            and world.holds(c.object, c.target)
        event = world.apply(action, force_fail=turn.event.forced_failure)
        assert (event.success, event.action, event.agent) == (turn.event.success, turn.event.action, turn.event.agent)
        staged |= staged_now and event.success
        steps += action.agent == "B" and action.verb != "done"
    goal = [(t.object, t.target) for t in setup.own_work] + [(c.object, setup.final)]
    success = world.goal_satisfied(goal) and (not setup.sequential or staged)
    assert (steps, success) == (ep.round, ep.success)
    return steps * Fraction(str(setup.costs.step)) + (not success) * Fraction(str(setup.costs.failure))


def main() -> None:
    data = ROOT / "data" / "decision"
    bases = {base.id: base for base in load_jsonl(data / "bases.jsonl", BaseScenario)}
    items = load_jsonl(data / "instances_dev.jsonl", Instance)
    rows, checks, branches, max_error = [], 0, 0, 0.0
    for item in items:
        base = bases[item.base_id]
        solver = Solver(base, item)
        ref = solver.reference()
        assert ref.optimal == item.reference and abs(ref.cost - item.cost) < 1e-9, item.id
        wanted = {**{name: item.q[cls] for name, cls in FORCED.items()}, "solver_optimal": item.cost,
                  "oracle": item.oracle_cost}
        exact = dict.fromkeys(wanted, Fraction(0))
        for outcome, p in item.outcomes().items():
            branches += 1
            for name in wanted:
                ep = Episode.start(solver.setup, outcome)
                world = ep.world.copy()
                belief = (Particle(outcome, 1.0, Episode.start(solver.setup, outcome)),) if name == "oracle" else None
                solver.rollout(ep, belief, FORCED.get(name))
                exact[name] += Fraction(str(p)) * replay_cost(world, ep)
        for name, value in exact.items():
            error = abs(float(value) - wanted[name])
            assert error < 1e-9, (item.id, name, float(value), wanted[name])
            max_error, checks = max(max_error, error), checks + 1
        rows.extend(run_instance(base, item, name, solver=solver) for name in STUBS)
    report = "Mean regret / mean expected realized cost\n\n" + table(summarize_rows(rows), STUBS) + "\n"
    assert report == (ROOT / "outputs" / "decision" / "stub_dev.md").read_text()
    print(f"{len(items)} dev instances, {branches} positive-probability outcomes, "
          f"{branches * len(exact)} replayed rollouts")
    print(f"{checks} exact expected-cost comparisons, 0 mismatches, maximum float error {max_error:.3g}")
    print("Reproduced the saved dev stub table.")


if __name__ == "__main__":
    main()
