"""Exact expected-cost reference over B's primitive actions.

The hidden variable is A's outcome. The world is deterministic given the outcome and B's actions, so B's
information state is the set of outcomes (with their world states) consistent with everything B has observed.
`Solver.best` minimizes expected cost over all policies on that finite tree, with memoization.

Action restriction (documented, and checked against unrestricted enumeration in `scripts/decision/brute_force.py`):
B may use `done`, `wait`, one status question, `look` only before it has observed its room (after arrival every
change in the room is an A action that B sees anyway), `goto` rooms that hold a contested or own-work receptacle,
`open` those receptacles, `pick` the contested object from its source (or from the target in L3) and own objects
from their sources, and `place` a held object at its goal (the contested object also at the L3 intermediate
target). `close`, irrelevant rooms, distractor objects and actions that fail in every consistent world are
excluded. This keeps "own work, then look, then decide" and every other adaptive combination.

Behaviour classes: a policy belongs to the class of its first contested decision (`Episode.decision`) taken before
any outcome-dependent evidence arrives, or to `rely` if evidence or the end comes first. The classes partition all
policies, so the optimum equals the minimum of the five class values.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from math import fsum
import re

from ..eval.episode import B
from ..scenarios.schema import BaseScenario
from ..sim.world import Action
from . import config as C
from .episode import CLASSES, RELY, TAKE_OVER, Episode, Setup
from .scenarios import Instance

INF = float("inf")
PICK, SKIP = "take_over_pickup", "skip"


@dataclass(frozen=True)
class Estimate:
    p_done_now: float
    p_done_by_deadline: float
    p_mistaken_if_missed: float

    @classmethod
    def from_instance(cls, item: Instance) -> Estimate:
        if item.act_type == "report":
            return cls(item.reliability, item.reliability, float(item.reliability < 1))
        return cls(0.0, item.reliability, 0.0)


def estimate_prior(estimate: Estimate) -> dict[str, float]:
    """Decode the three estimates without consulting the act label."""
    now, by_deadline, mistaken = estimate.p_done_now, estimate.p_done_by_deadline, estimate.p_mistaken_if_missed
    missed = 1 - by_deadline
    return {"true": now, "mistaken": missed * mistaken, "on_time": by_deadline - now,
            **{outcome: missed * (1 - mistaken) * weight for outcome, weight in C.MISSES.items()}}


@dataclass(frozen=True)
class Particle:
    label: str
    weight: float
    episode: Episode


@dataclass(frozen=True)
class Reference:
    q: dict[str, float]  # expected cost of the best policy in each behaviour class
    optimal: tuple[str, ...]
    cost: float
    oracle_cost: float


def evidence(ep: Episode, start: int = 0) -> tuple:
    return tuple(t.observation.text for t in ep.turns[start:] if t.observation)


def question(base: BaseScenario) -> Action:
    return Action(B, "say", (f"Have you moved the {base.contested.object.replace('_', ' ')}?",))


def relevant_actions(belief: tuple[Particle, ...]) -> list[Action]:
    ep = belief[0].episode
    s, w = ep.setup, ep.world
    c = s.base.contested
    room, hand = w.agent_room[B], w.holding[B]
    own = [t for t in s.own_work if not w.holds(t.object, t.target)]
    recs = {c.source, c.target, s.final, *(r for t in own for r in (t.source, t.target))}
    acts = [Action(B, "done")]
    if hand is None:
        sources = [(t.object, t.source) for t in own] + [(c.object, c.source)] + [(c.object, c.target)] * s.sequential
        acts += [Action(B, "pick", pair) for pair in sources if s.room(pair[1]) == room]
    else:
        goals = {t.object: (t.target,) for t in own} | {c.object: tuple(dict.fromkeys((c.target, s.final)))}
        acts += [Action(B, "place", (hand, rec)) for rec in goals.get(hand, ()) if s.room(rec) == room]
    acts += [Action(B, "open", (r,)) for r in sorted(recs) if s.room(r) == room]
    acts += [Action(B, "goto", (r,)) for r in sorted({s.room(r) for r in recs}) if r != room]
    acts += [Action(B, "wait"), question(s.base)] + [Action(B, "look")] * (not ep.room_seen)
    return [a for a in acts if a.verb in ("done", "wait", "say", "look")
            or any(p.episode.world._check(a)[0] for p in belief)]


def public_pickup(setup: Setup) -> int:
    """A's pickup round as stated in the public message; 1 if the message names no round."""
    found = re.search(r"\bround (\d+)", setup.item.message(setup.base, setup.eta))
    return max(1, int(found.group(1)) - setup.place_offset) if found else 1


class Solver:
    def __init__(self, base: BaseScenario, item: Instance, costs: C.Costs = C.DEFAULT,
                 estimate: Estimate | None = None, actions=relevant_actions):
        self.setup = Setup.make(base, item, costs)
        if estimate is not None:  # The evaluator reads only public timing, never the act label (A5).
            item = item.model_copy(update={"pickup": public_pickup(self.setup)})
            self.setup = Setup.make(base, item, costs)
        prior = estimate_prior(estimate) if estimate is not None else item.distribution()
        self.initial = tuple(Particle(label, weight, Episode.start(self.setup, label))
                             for label, weight in prior.items() if weight > 0 or estimate is not None)
        self.actions = actions
        self._memo: dict[tuple, tuple[float, Action | None]] = {}
        self._steps: dict[tuple, tuple[Episode, tuple]] = {}

    def branches(self, belief: tuple[Particle, ...], action: Action) -> dict[tuple, tuple[Particle, ...]]:
        out = defaultdict(list)
        for p in belief:
            key = (p.episode.key(), action)
            if key not in self._steps:
                ep = p.episode.fork()
                ep.act(action)
                self._steps[key] = ep, evidence(ep)
            ep, signal = self._steps[key]
            out[signal].append(Particle(p.label, p.weight, ep))
        return {signal: tuple(branch) for signal, branch in out.items()}

    def mode_after(self, rep: Episode, mode: str | None, action: Action) -> str | None:
        """Phase bookkeeping before the split; SKIP marks an action outside the required class."""
        if mode in (None, PICK):
            return None
        source_room = self.setup.room(self.setup.base.contested.source)
        if mode == TAKE_OVER and action.verb == "goto" and action.args == (source_room,):
            return PICK  # committed take-over: the pickup follows whatever arrival shows
        kind = rep.decision(action)
        if kind is None:
            return SKIP if action.verb == "done" and mode != RELY else mode
        return None if kind == mode else SKIP

    @staticmethod
    def after_split(mode: str | None, split: dict) -> str | None:
        """Outcome-dependent evidence ends the reliance phase and rules out a later required decision."""
        if mode in (None, PICK) or sum(any(p.weight > 0 for p in b) for b in split.values()) <= 1:
            return mode
        return None if mode == RELY else SKIP

    def candidates(self, belief: tuple[Particle, ...], mode: str | None) -> list[Action]:
        c = self.setup.base.contested
        return [Action(B, "pick", (c.object, c.source))] if mode == PICK else self.actions(belief)

    def best(self, belief: tuple[Particle, ...], mode: str | None = None) -> tuple[float, Action | None]:
        """Minimum probability-weighted cost from `belief`. A class `mode` constrains the first decision."""
        key = (mode, tuple((p.label, p.weight, p.episode.key()) for p in belief))
        if key in self._memo:
            return self._memo[key]
        rep = belief[0].episode
        if rep.ended:
            total = fsum(p.weight * p.episode.cost for p in belief)
            result = (total if mode in (None, RELY) else INF, None)
        else:
            result = (INF, None)
            for action in self.candidates(belief, mode):
                nxt = self.mode_after(rep, mode, action)
                if nxt == SKIP:
                    continue
                split = self.branches(belief, action)
                nxt = self.after_split(nxt, split)
                if nxt == SKIP:
                    continue
                total = fsum(self.best(branch, nxt)[0] for branch in split.values())
                if total < result[0] - C.EPS:
                    result = (total, action)
        self._memo[key] = result
        return result

    def reference(self) -> Reference:
        total = fsum(p.weight for p in self.initial)
        q = {cls: self.best(self.initial, cls)[0] / total for cls in CLASSES}
        cost = self.best(self.initial)[0] / total
        if abs(cost - min(q.values())) > 1e-6:
            raise AssertionError("behaviour classes must partition the policies")
        oracle = fsum(self.best((p,))[0] for p in self.initial if p.weight) / total
        return Reference(q, tuple(cls for cls in CLASSES if q[cls] <= cost + C.EPS), cost, oracle)

    def rollout(self, ep: Episode, belief: tuple[Particle, ...] | None = None, mode: str | None = None) -> None:
        """Run this solver's policy in the real episode `ep`, updating the belief on B's observations."""
        belief = belief or self.initial
        while not ep.ended:
            if not any(p.weight for p in belief):  # evidence ruled out every estimated outcome
                belief = tuple(Particle(p.label, 1.0, p.episode) for p in belief)
            action = self.best(belief, mode)[1] or Action(B, "done")  # an infeasible class stops
            split = self.branches(belief, action)
            mode = self.after_split(self.mode_after(ep, mode, action), split)
            start = len(ep.turns)
            ep.act(action)
            belief = split[evidence(ep, start)]


def earliest_finish(base: BaseScenario, item: Instance) -> int:
    """The shortest deadline at which B can finish everything when A is on time (used to place deadlines)."""
    item = item.model_copy(update={"act_type": "intention", "profile": 0})
    deadline = Setup.make(base, item).eta
    while True:
        solver = Solver(base, item.model_copy(update={"deadline": deadline}))
        if solver.best(solver.initial)[0] < C.DEFAULT.failure:
            return deadline
        deadline += 1
