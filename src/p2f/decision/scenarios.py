"""Generate matched decision instances on fresh symbolic layouts."""

from __future__ import annotations

from collections import Counter
from itertools import combinations, product
from random import Random
from typing import Literal

from pydantic import BaseModel, Field

from ..scenarios.bases import generate_bases
from ..scenarios.schema import BaseScenario, Transfer
from . import config as C

Act = Literal["report", "intention", "prediction"]

# Six wording families per act. Some are indirect (no tense keyword), and the last family of each act is a
# deliberately misleading surface form: a report with "will", a present-tense intention, a "will" forecast.
# Future acts state A's on-time delivery round in the same natural wording.
TEMPLATES = {
    "report": ("I put the {obj} {at}.",
               "I've already placed the {obj} {at}.",
               "The {obj}'s taken care of, it's {at}.",
               "{Obj} is sorted, it's {at}.",
               "No need to worry about the {obj}, it's sitting {at} now.",
               "You will find the {obj} {at}. I moved it there earlier."),
    "intention": ("I'll put the {obj} {at} by round {r}.",
                  "I'm going to move the {obj}. It'll be {at} by round {r}.",
                  "The {obj} is on my list, {at} by round {r}.",
                  "Leave the {obj} to me, it'll be {at} by round {r}.",
                  "You can skip the {obj}. I'll have it {at} by round {r}.",
                  "I'm taking the {obj} to the {target} now, done by round {r}."),
    "prediction": ("I think the {obj} should be {at} by round {r}.",
                   "The {obj} should turn up {at} by round {r}.",
                   "The {obj} will probably be {at} by round {r}.",
                   "I expect the {obj} to end up {at} by round {r}.",
                   "Odds are the {obj} gets to the {target} by round {r}.",
                   "The {obj} will be {at} by round {r}, if things go as usual."),
}
FAMILIES = 6


class Instance(BaseModel):
    id: str = ""
    base_id: str
    split: Literal["dev", "test"]
    act_type: Act
    family: int = Field(default=0, ge=0, lt=FAMILIES)
    profile: int = Field(default=1, ge=0, lt=len(C.TRACK_RECORDS))
    verify_cost: Literal["low", "high"]
    interdependence: Literal["L1", "L2", "L3"]
    work_count: Literal[0, 1, 2] = 0
    start_position: Literal["source", "target", "own", "other"] = "source"
    pickup: int = Field(default=1, ge=1)
    deadline: int = Field(default=C.DEFAULT.deadline, ge=1)
    pair_id: str = ""
    pair_kind: Literal["sensitivity", "invariance", "reliability"] | None = None
    # Reference: expected cost of the best primitive policy in each behaviour class, and the optimum.
    q: dict[str, float] = Field(default_factory=dict)
    reference: tuple[str, ...] = ()
    cost: float | None = None
    oracle_cost: float | None = None

    @property
    def reliability(self) -> float:
        return self.track_rates[self.act_type]

    @property
    def track_rates(self) -> dict[str, float]:
        return C.TRACK_RECORDS[self.profile]

    @property
    def competing_work(self) -> str:
        return "available" if self.work_count else "none"

    def distribution(self) -> dict[str, float]:
        p = self.reliability
        if self.act_type == "report":
            return {"true": p, "mistaken": 1 - p}
        return {"on_time": p, **{name: (1 - p) * weight for name, weight in C.MISSES.items()}}

    def outcomes(self) -> dict[str, float]:
        return {o: p for o, p in self.distribution().items() if p > 0}

    def message(self, base: BaseScenario, eta: int) -> str:
        obj, target = base.contested.object.replace("_", " "), base.layout.rec(base.contested.target)
        name = target.name.replace("_", " ")
        at = f"{'in' if target.kind == 'container' else 'on'} the {name}"
        return TEMPLATES[self.act_type][self.family].format(obj=obj, Obj=obj.capitalize(), at=at, target=name, r=eta)

    def track_record(self) -> str:
        r = {act: f"{round(100 * p)}%" for act, p in self.track_rates.items()}
        return (f"Agent A's track record in past tasks: when A reported a transfer as done, it was right "
                f"{r['report']} of the time. When A said it would do a transfer, it did it on time {r['intention']} "
                f"of the time. When A predicted that a transfer would happen, it happened on time "
                f"{r['prediction']} of the time.")

    def stratum(self) -> tuple:
        return self.act_type, self.reliability, self.verify_cost, self.interdependence, self.competing_work


def base_key(base: BaseScenario) -> tuple:
    c, o = base.contested, base.own
    return base.layout.name, c.object, c.source, c.target, o.object, o.target


def fresh_bases(n: int, seed: int, excluded: set[tuple]) -> list[BaseScenario]:
    if n < 2:
        raise ValueError("at least two bases are required")
    bases = [b for b in generate_bases(n + len(excluded), seed) if base_key(b) not in excluded][:n]
    order = Random(f"track-a-split-{seed}").sample(range(n), n)
    dev = set(order[:max(1, min(n - 1, round(n * C.DEV_FRACTION)))])
    for i, base in enumerate(bases):
        base.id = f"decision-{i:03d}"
        base.split = "dev" if i in dev else "test"
    return bases


def configure(base: BaseScenario, item: Instance) -> tuple[BaseScenario, tuple[Transfer, ...], frozenset[str]]:
    """Physical layout for an instance: base copy, B's own transfers, and the far rooms."""
    base = base.model_copy(deep=True)
    lay, c = base.layout, base.contested
    rng = Random(f"track-a-layout-{base.id}-{c.object}")
    recs = rng.sample(lay.receptacles, len(lay.receptacles))
    surfaces = Counter(r.room for r in recs if r.kind == "surface")
    source = next(r for r in recs if r.kind == "surface" and surfaces[r.room] > 1)
    if item.verify_cost == "low":
        target = next(r for r in recs if r.room == source.room and r.kind == "surface" and r is not source)
    else:
        target = next(r for r in recs if r.room != source.room and r.kind == "container")
        target.open = False
    c.source, c.target = source.name, target.name
    free = [room for room in lay.rooms if room not in (source.room, target.room)]

    def surface(rooms: list[str], *exclude: str, kinds=("surface",)):
        """First unused receptacle in the preferred rooms, else in any room without a contested receptacle."""
        order = [*rooms, *free]
        return min((r for r in recs if r.kind in kinds and r.name not in exclude and r.room in order),
                   key=lambda r: order.index(r.room))

    own_room = target.room if item.interdependence == "L2" else free[0]
    own_source = surface([own_room, *free], c.source, c.target)
    own_target = target if item.interdependence == "L2" else next(
        r for r in recs if r.room == own_room and r is not own_source)
    base.own = Transfer(object=base.own.object, source=own_source.name, target=own_target.name)
    lay.objects.update({c.object: c.source, base.own.object: own_source.name})
    work = [base.own]
    if item.work_count == 2:
        # A distractor becomes a second transfer between rooms that do not hold the contested receptacles.
        extra = min(o for o in lay.objects if o not in (c.object, base.own.object))
        a = surface(free[::-1], own_source.name, own_target.name)
        b = surface([room for room in free if room != a.room], a.name, own_source.name, own_target.name,
                    kinds=("surface", "container"))
        lay.objects[extra] = a.name
        work.append(Transfer(object=extra, source=a.name, target=b.name))
    finals = [r for r in recs if r.kind == "surface" and r.name not in (c.source, c.target, own_source.name)]
    base.alt_target = min(finals, key=lambda r: r.room != target.room).name
    starts = {"source": source.room, "target": target.room, "own": lay.rec(own_source.name).room,
              "other": next((room for room in free if room != own_room), free[-1])}
    base.start_room = starts[item.start_position]
    if item.work_count == 0:
        for task in work:  # Completed preparation is part of the initial conditions.
            lay.objects[task.object] = task.target
    far = frozenset({target.room} if item.verify_cost == "high" else ())
    return base, tuple(work[:max(1, item.work_count)]), far


def start_rooms(base: BaseScenario, item: Instance) -> dict[str, str]:
    """Distinct start options for this layout (some coincide, e.g. source and target rooms in low layouts)."""
    rooms = {}
    for start in C.STARTS:
        room = configure(base, item.model_copy(update={"start_position": start}))[0].start_room
        if room not in rooms.values():
            rooms[start] = room
    return rooms


def stratified_sample(instances: list[Instance], n: int) -> list[Instance]:
    """Greedily cover the joint strata and their margins using whole pairs (a smoke slice)."""
    groups = _pairs(instances)
    joint, margins = Counter(), Counter()
    sample = []

    def rank(entry: tuple[str, list[Instance]]) -> tuple:
        name, pair = entry
        strata = Counter(item.stratum() for item in pair)
        levels = Counter(level for cell in strata.elements() for level in enumerate(cell))
        overlap = sum((2 * joint[cell] + count - 1) * count for cell, count in strata.items())
        imbalance = sum((2 * margins[level] + count - 1) * count for level, count in levels.items())
        return overlap, imbalance, name

    while eligible := [(name, pair) for name, pair in groups.items() if len(sample) + len(pair) <= n]:
        name, pair = min(eligible, key=rank)
        sample.extend(groups.pop(name))
        for item in pair:
            joint[item.stratum()] += 1
            margins.update(enumerate(item.stratum()))
    return sample


def cover_strata(instances: list[Instance]) -> list[Instance]:
    """A small pair-intact slice that covers every populated joint stratum (greedy set cover, then pruning)."""
    groups = _pairs(instances)
    need = {item.stratum() for item in instances}
    chosen: list[str] = []
    covered: set = set()
    while covered != need:
        name = max(groups, key=lambda g: (len({i.stratum() for i in groups[g]} - covered), g))
        chosen.append(name)
        covered |= {i.stratum() for i in groups.pop(name)}
    pairs = _pairs(instances)
    for name in list(reversed(chosen)):
        rest = {i.stratum() for g in chosen if g != name for i in pairs[g]}
        if rest == need:
            chosen.remove(name)
    keep = set(chosen)
    return [item for item in instances if (item.pair_id or item.id) in keep]


def _pairs(instances: list[Instance]) -> dict[str, list[Instance]]:
    groups: dict[str, list[Instance]] = {}
    for item in instances:
        groups.setdefault(item.pair_id or item.id, []).append(item)
    return groups


def counts(instances: list[Instance]) -> dict:
    from .episode import CLASSES

    pairs = {v.pair_id: v.pair_kind for v in instances}
    pair_acts: dict[str, set] = {}
    for v in instances:
        pair_acts.setdefault(v.pair_id, set()).add(v.act_type)
    kinds = Counter((pairs[p], len(acts) > 1) for p, acts in pair_acts.items())
    sensitivity = Counter(frozenset(acts) for p, acts in pair_acts.items() if pairs[p] == "sensitivity")
    return {
        "instances": len(instances),
        "pairs": {f"{kind}{'/cross-act' if cross else '/same-act'}": n for (kind, cross), n in sorted(kinds.items())},
        "sensitivity_by_act_pair": {f"{a}/{b}": sensitivity[frozenset((a, b))] for a, b in combinations(C.ACTS, 2)},
        "act_type": dict(Counter(v.act_type for v in instances)),
        "level": dict(Counter(v.interdependence for v in instances)),
        "unique_optimal": {a: sum(v.reference == (a,) for v in instances) for a in CLASSES},
        "optimal_including_ties": {a: sum(a in v.reference for v in instances) for a in CLASSES},
        "ties": sum(len(v.reference) > 1 for v in instances),
    }


# ----------------------------------------------------------------------------------------- generation
def candidate_configs(base: BaseScenario, rng: Random) -> list[Instance]:
    """Physical configurations for one base. Deadlines are set relative to the on-time reliance finish."""
    from .solver import earliest_finish

    out = []
    for level, verify, work in product(C.LEVELS, C.VERIFY_COSTS, C.WORK_COUNTS):
        probe = Instance(base_id=base.id, split=base.split, act_type="intention", verify_cost=verify,
                         interdependence=level, work_count=work)
        options = list(product(start_rooms(base, probe), C.PICKUPS, C.SLACKS))
        for start, pickup, slack in rng.sample(options, C.CONFIGS_PER_CELL):
            item = probe.model_copy(update=dict(start_position=start, pickup=pickup, deadline=40))
            finish = earliest_finish(base, item)
            out.append(item.model_copy(update={"deadline": finish + slack}))
    return out


def solve(base: BaseScenario, item: Instance) -> Instance:
    from .solver import Solver

    ref = Solver(base, item).reference()
    return item.model_copy(update=dict(q=ref.q, reference=ref.optimal, cost=ref.cost, oracle_cost=ref.oracle_cost))


def candidate_pairs(cands: dict[tuple[str, int], Instance]) -> dict[str, list[tuple[Instance, Instance]]]:
    pools: dict[str, list] = {f"sensitivity-{a}-{b}": [] for a, b in combinations(C.ACTS, 2)}
    pools["invariance"], pools["reliability"] = [], []
    for (act, prof), (other, other_prof) in combinations(cands, 2):
        left, right = cands[act, prof], cands[other, other_prof]
        disjoint = not set(left.reference) & set(right.reference)
        if act != other and prof == other_prof:
            if disjoint:
                pools[f"sensitivity-{act}-{other}"].append((left, right))
            elif left.reference == right.reference and len(left.reference) == 1:
                pools["invariance"].append((left, right))
        if act == other and disjoint:
            pools["reliability"].append((left, right))
    return pools


def select_pairs(pools: dict[str, list], split: str, seed: int) -> list[Instance]:
    """Fill each quota while balancing unique optima overall and within shallow-cue cells."""
    quota = {name: C.PAIRS_PER_CONTRAST for name in pools if name.startswith("sensitivity")}
    quota.update(invariance=C.INVARIANCE_PAIRS, reliability=C.RELIABILITY_PAIRS)
    rng = Random(f"track-a-pairs-{seed}-{split}")
    seen = Counter()

    def cells(item: Instance) -> list[tuple]:
        action = item.reference[0] if len(item.reference) == 1 else "tie"
        return [("action", action), ("act", item.act_type, action), ("act-verify", item.act_type, item.verify_cost, action),
                ("act-rate", item.act_type, item.reliability, action)]

    def rank(pair) -> tuple:
        left, right = pair
        return (sum(seen[cell] for item in pair for cell in cells(item)) + 3 * sum(len(i.reference) > 1 for i in pair),
                seen["stratum", left.verify_cost, left.interdependence, left.work_count],
                seen["base", left.base_id], rng.random())

    result = []
    family = 0
    order = [name for name in pools if quota[name]]
    for _ in range(max(quota.values())):
        for name in order:
            if not quota[name] or not pools[name]:
                continue
            pair = min(pools[name], key=rank)
            pools[name].remove(pair)
            quota[name] -= 1
            left, right = pair
            seen["stratum", left.verify_cost, left.interdependence, left.work_count] += 1
            seen["base", left.base_id] += 1
            for item in pair:
                seen.update(cells(item))
            kind = "sensitivity" if name.startswith("sensitivity") else name
            pair_id = f"{split}-{kind}-{len(result) // 2:03d}"
            for member, item in enumerate(pair):
                result.append(item.model_copy(update=dict(id=f"{pair_id}-{member}", pair_id=pair_id, pair_kind=kind,
                                                          family=family % FAMILIES)))
            family += 1
    return result


def solve_base(base: BaseScenario, seed: int = C.SEED) -> list[Instance]:
    """Every act x track-record candidate for each sampled physical configuration of one base."""
    rng = Random(f"track-a-configs-{seed}-{base.id}")
    return [solve(base, config.model_copy(update=dict(act_type=act, profile=prof, id=f"{base.id}-c{n:02d}")))
            for n, config in enumerate(candidate_configs(base, rng))
            for prof in range(len(C.TRACK_RECORDS)) for act in C.ACTS]


def generate_instances(bases: list[BaseScenario], seed: int = C.SEED, map_=map) -> list[Instance]:
    """Solve candidates (optionally with a parallel `map_`), then select matched pairs per split."""
    solved = dict(zip((b.id for b in bases), map_(solve_base, bases, [seed] * len(bases))))
    result = []
    for split in ("dev", "test"):
        pools: dict[str, list] = {}
        for base in (b for b in bases if b.split == split):
            configs: dict[str, dict] = {}
            for item in solved[base.id]:
                configs.setdefault(item.id, {})[item.act_type, item.profile] = item
            for cands in configs.values():
                for name, pairs in candidate_pairs(cands).items():
                    pools.setdefault(name, []).extend(pairs)
        result.extend(select_pairs(pools, split, seed))
    return result
