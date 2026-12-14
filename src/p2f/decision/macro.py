"""The build-12 macro-action class, kept only as a descriptive tool.

It is NOT the reference. It shows how much the old macro class (rely is terminal; no "own work, then look,
then decide") misses relative to the primitive-policy optimum in `solver.py` (audit finding A1).
"""

from __future__ import annotations

from collections import defaultdict
from math import fsum

from ..eval.episode import B
from ..sim.world import Action
from .episode import ASK, CLASSES, TAKE_OVER, VERIFY, WAIT, Episode
from .solver import Particle, Solver, evidence, question


def _go(ep: Episode, rec: str) -> None:
    room = ep.setup.room(rec)
    if ep.world.agent_room[B] != room:
        ep.act(Action(B, "goto", (room,)))
    if not ep.ended and not ep.world.receptacles[rec].is_open:
        ep.act(Action(B, "open", (rec,)))


def _transfer(ep: Episode, obj: str, source: str, target: str) -> bool:
    for verb, rec in (("pick", source), ("place", target)):
        if verb == "pick" and ep.world.holding[B] == obj:
            continue
        _go(ep, rec)
        turn = ep.act(Action(B, verb, (obj, rec)))
        if turn is None or not turn.event.success:
            return False
    return True


def macro(ep: Episode, name: str) -> None:
    s, c = ep.setup, ep.setup.base.contested
    if name == VERIFY:  # the contested location nearest to B (the source unless B is at the target)
        rec = c.target if ep.world.agent_room[B] == s.target_room else c.source
        if ep.world.agent_room[B] != s.room(rec):
            ep.act(Action(B, "goto", (s.room(rec),)))
        else:
            ep.act(Action(B, "look") if ep.world.receptacles[rec].is_open else Action(B, "open", (rec,)))
        return
    if name == ASK:
        ep.act(question(s.base))
        return
    if name == WAIT:
        ep.act(Action(B, "wait"))
        return
    if name == TAKE_OVER and not _transfer(ep, c.object, c.source, c.target):
        return
    for task in s.own_work:
        if not ep.ended and not ep.world.holds(task.object, task.target):
            if not _transfer(ep, task.object, task.source, task.target):
                return
    if s.sequential and not ep.ended and not ep.contested_satisfied:
        if not _transfer(ep, c.object, c.target, s.final):
            return
    if not ep.ended:
        ep.act(Action(B, "done"))


class MacroSolver:
    """Exact optimum within the macro class (weighted totals), with belief partitioned by B's observations."""

    def __init__(self, solver: Solver):
        self.initial = solver.initial
        self._memo: dict[tuple, float] = {}

    def _value(self, belief: tuple[Particle, ...]) -> float:
        key = tuple((p.label, p.weight, p.episode.key()) for p in belief)
        if key not in self._memo:
            self._memo[key] = min(self.cost(belief, name) for name in CLASSES)
        return self._memo[key]

    def cost(self, belief: tuple[Particle, ...], name: str) -> float:
        branches = defaultdict(list)
        for p in belief:
            ep = p.episode.fork()
            macro(ep, name)
            branches[evidence(ep)].append(Particle(p.label, p.weight, ep))
        total = 0.0
        for branch in branches.values():
            ended = [p for p in branch if p.episode.ended]
            live = tuple(p for p in branch if not p.episode.ended)
            total += fsum(p.weight * p.episode.cost for p in ended)
            if live:  # every macro uses at least one round, so this recursion ends at the deadline
                total += self._value(live)
        return total

    def reference(self) -> dict[str, float]:
        total = fsum(p.weight for p in self.initial)
        return {name: self.cost(self.initial, name) / total for name in CLASSES}

