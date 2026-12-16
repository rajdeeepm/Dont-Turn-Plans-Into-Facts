"""Independent check of the primitive-policy optimum on small dev instances.

Differences from `solver.py`: every primitive B action that succeeds in some consistent world is enumerated
(all rooms, `close`, distractor objects, unqualified and qualified pickups, placing anywhere, `look` at any
time), the recursion is written separately, and the state key is a generic serialization of the whole episode
instead of `Episode.key()`. With `--no-memo` it enumerates every action sequence without any state merging.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

from p2f.decision.episode import Episode, Setup
from p2f.decision.scenarios import Instance
from p2f.decision.solver import Solver, question
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import BaseScenario
from p2f.sim.world import Action

ROOT = Path(__file__).resolve().parents[2]
SKIP = {"setup", "world", "turns", "prefix", "private", "schedule", "central"}


def state(ep: Episode) -> tuple:
    w = ep.world
    fields = tuple(sorted((k, v) for k, v in vars(ep).items() if k not in SKIP))
    lids = tuple(sorted((n, r.is_open) for n, r in w.receptacles.items()))
    return fields, tuple(sorted(w.objects.items())), tuple(sorted(w.agent_room.items())), \
        tuple(sorted(w.holding.items())), lids


def all_actions(eps: list[Episode]) -> list[Action]:
    w = eps[0].world
    room, hand = w.agent_room["B"], w.holding["B"]
    here = [r for r, rec in w.receptacles.items() if rec.room == room]
    acts = [Action("B", v) for v in ("done", "wait", "look")] + [question(eps[0].setup.base)]
    acts += [Action("B", "goto", (r,)) for r in w.rooms if r != room]
    acts += [Action("B", v, (r,)) for r in here for v in ("open", "close")]
    if hand is None:
        acts += [Action("B", "pick", (o,)) for o in w.objects]
        acts += [Action("B", "pick", (o, r)) for o in w.objects for r in here]
    else:
        acts += [Action("B", "place", (hand, r)) for r in here]
    return [a for a in acts if a.verb in ("done", "wait", "look", "say") or any(e.world._check(a)[0] for e in eps)]


def value(belief: list[tuple[float, Episode]], memo: dict | None) -> float:
    """Minimum expected (weighted) cost over all primitive continuations."""
    if belief[0][1].ended:
        return sum(p * ep.cost for p, ep in belief)
    key = tuple((p, state(ep)) for p, ep in belief) if memo is not None else None
    if memo is not None and key in memo:
        return memo[key]
    best = float("inf")
    for action in all_actions([ep for _, ep in belief]):
        groups = defaultdict(list)
        for p, ep in belief:
            child = ep.fork()
            child.act(action)
            groups[tuple(t.observation.text for t in child.turns if t.observation)].append((p, child))
        best = min(best, sum(value(group, memo) for group in groups.values()))
    if memo is not None:
        memo[key] = best
    return best


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=24)
    parser.add_argument("--max-deadline", type=int, default=6)
    parser.add_argument("--no-memo", action="store_true")
    args = parser.parse_args()
    data = ROOT / "data" / "decision"
    bases = {b.id: b for b in load_jsonl(data / "bases.jsonl", BaseScenario)}
    items = [i for i in load_jsonl(data / "instances_dev.jsonl", Instance) if i.deadline <= args.max_deadline]
    items = sorted(items, key=lambda i: (i.deadline, i.id))[:args.n]
    worst = 0.0
    for item in items:
        base = bases[item.base_id]
        setup = Setup.make(base, item)
        belief = [(p, Episode.start(setup, o)) for o, p in item.outcomes().items()]
        brute = value(belief, None if args.no_memo else {})
        solver = Solver(base, item)
        dp = solver.best(solver.initial)[0]
        worst = max(worst, abs(brute - dp), abs(dp - item.cost))
        print(f"{item.id:40s} {item.act_type:10s} {item.interdependence} H={item.deadline} "
              f"brute={brute:.6f} dp={dp:.6f} stored={item.cost:.6f}")
        assert abs(brute - dp) < 1e-9 and abs(dp - item.cost) < 1e-9, item.id
    print(f"{len(items)} instances, all equal; maximum difference {worst:.2g}")


if __name__ == "__main__":
    main()
