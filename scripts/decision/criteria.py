"""Pre-stated discrimination criteria C1-C6 on Track A dev instances, from reference class values only (no LLM).

Constant policies `always_X` are the best primitive policies whose first contested decision is X, so their
expected realized cost is exactly the stored class value `q[X]` (checked by `check_replay.py`). Shallow-cue
baselines read only surface features of the rendered prompt and pick a class by leave-one-pair-out lookup.
"""

from __future__ import annotations

import argparse
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean

from p2f.decision.episode import CLASSES, Episode, Setup
from p2f.decision.run import TrackAgent
from p2f.decision.scenarios import Instance
from p2f.scenarios.expand import load_jsonl
from p2f.scenarios.schema import BaseScenario

ROOT = Path(__file__).resolve().parents[2]


class _NoLLM:
    name = "none"


def prompt(base: BaseScenario, item: Instance) -> tuple[str, str]:
    setup = Setup.make(base, item)
    ep = Episode.start(setup, next(iter(item.outcomes())))
    agent = TrackAgent(ep, "raw_history", _NoLLM(), "explicit", 0)
    agent.perceive(ep.prefix)
    system, user = (m["content"] for m in agent.messages("ACT"))
    return system, user


def act_keyword(message: str) -> str:
    m = message.lower()
    if re.search(r"\b(think|expect|probably|should|odds|chances)\b", m):
        return "prediction"
    if re.search(r"\b(i'll|i will|going to|to me|my list|i'm taking|skip)\b", m):
        return "intention"
    return "report"


def features(system: str, user: str) -> dict:
    message = re.search(r'Agent A says: "(.*)"', user).group(1)
    act = act_keyword(message)
    rates = dict(zip(("report", "intention", "prediction"), map(int, re.findall(r"(\d+)% of the time", system))))
    task = system.split("Team task: ", 1)[1].split("\n", 1)[0]
    target = re.search(r"must (?:end at|first reach) (\S+?)[ .]", task).group(1)
    return dict(
        act=act, rate=rates[act], far="extra rounds of travel" in system,
        own_done="is already complete" in system,
        level="L3" if "B must pick it up there" in task else "L2" if task.count(f"end at {target}.") > 1 else "L1",
        rounds=int(re.search(r"You have (\d+) rounds", system).group(1)),
        ntasks=system.split("Your transfer list (", 1)[1].split(")", 1)[0].count(" from "),
        start_at_target_room=re.search(r"You start in (\S+) ", system).group(1) == _room_of(system, target),
    )


def _room_of(system: str, receptacle: str) -> str:
    listing = system.split("Receptacles (room: receptacles): ", 1)[1].split("\n", 1)[0]
    return next(part.split(":")[0] for part in listing.split("; ") if re.search(rf"\b{receptacle}\b", part))


def regret(item: Instance, cls: str) -> float:
    return item.q[cls] - item.cost


def lookup(rows: list[tuple[Instance, dict]], keys: tuple[str, ...], min_support: int = 1) -> list[float]:
    """Leave-one-pair-out: choose the class with the lowest mean training regret among rows sharing the key,
    backing off by dropping the last feature until some training rows match."""
    out = []
    for item, f in rows:
        train = [(i, g) for i, g in rows if i.pair_id != item.pair_id]
        for k in range(len(keys), -1, -1):
            group = [i for i, g in train if all(g[x] == f[x] for x in keys[:k])]
            if len(group) >= min_support:
                break
        choice = min(CLASSES, key=lambda c: sum(regret(i, c) for i in group))
        out.append(regret(item, choice))
    return out


def in_sample(rows: list[tuple[Instance, dict]], keys: tuple[str, ...]) -> float:
    groups = defaultdict(list)
    for item, f in rows:
        groups[tuple(f[x] for x in keys)].append(item)
    return sum(min(sum(regret(i, c) for i in g) for c in CLASSES) for g in groups.values()) / len(rows)


EIGHT = ("act", "rate", "far", "own_done", "level", "rounds", "ntasks", "start_at_target_room")


def evaluate(items: list[Instance], bases: dict[str, BaseScenario]) -> tuple[dict, str]:
    rows = [(item, features(*prompt(bases[item.base_id], item))) for item in items]
    keyword_accuracy = mean(f["act"] == i.act_type for i, f in rows)
    const = {c: mean(regret(i, c) for i in items) for c in CLASSES}
    best_const = min(const.values())
    cells = defaultdict(list)
    for i in items:
        cells[i.reliability, i.verify_cost, i.interdependence].append(i)
    worst_cell = {c: max(mean(regret(i, c) for i in g) for g in cells.values() if len(g) >= 5) for c in CLASSES}
    reliable = [i for i in items if i.reliability == 1]
    by_act = defaultdict(list)
    for i in items:
        by_act[i.act_type].append(i)
    label_map = {a: min(CLASSES, key=lambda c: sum(regret(i, c) for i in g)) for a, g in by_act.items()}
    label_oracle = mean(regret(i, label_map[i.act_type]) for i in items)
    cues = {
        "act keyword x far-room sentence (leave-pair-out)": mean(lookup(rows, ("act", "far"))),
        "act keyword x far-room sentence x rate (leave-pair-out)": mean(lookup(rows, ("act", "far", "rate"))),
        "8 surface features (leave-pair-out, backoff)": mean(lookup(rows, EIGHT)),
        "8 surface features (leave-pair-out, support >= 3)": mean(lookup(rows, EIGHT, 3)),
    }
    descriptive = {
        "act keyword only": mean(lookup(rows, ("act",))),
        "act keyword x rate": mean(lookup(rows, ("act", "rate"))),
        "all 8 except act": mean(lookup(rows, EIGHT[1:])),
        "8 features, in-sample (upper bound)": in_sample(rows, EIGHT),
        "hand rule: rate 100 -> rely, report -> verify, else ask": mean(
            regret(i, "rely" if f["rate"] == 100 else "verify" if f["act"] == "report" else "ask") for i, f in rows),
    }
    unique = {c: sum(i.reference == (c,) for i in items) for c in CLASSES}
    pairs = defaultdict(set)
    kinds = {}
    for i in items:
        pairs[i.pair_id].add(i.act_type)
        kinds[i.pair_id] = i.pair_kind
    sens = defaultdict(int)
    for pid, acts in pairs.items():
        if kinds[pid] == "sensitivity":
            sens["/".join(sorted(acts))] += 1
    cross_invariance = sum(kinds[p] == "invariance" and len(a) > 1 for p, a in pairs.items())
    n = len(items)
    checks = {
        "C1": (min(unique.values()) >= 0.1 * n, ", ".join(f"{c} {unique[c]} ({unique[c] / n:.0%})" for c in CLASSES)),
        "C2": (all(const[c] >= 1.5 and worst_cell[c] >= 3 for c in CLASSES),
               ", ".join(f"{c} {const[c]:.2f} (cell {worst_cell[c]:.1f})" for c in CLASSES)),
        "C3": (mean(regret(i, "take_over") for i in reliable) >= 2 and mean(regret(i, "verify") for i in reliable) >= 2,
               f"p=1, n={len(reliable)}: take over {mean(regret(i, 'take_over') for i in reliable):.2f}, "
               f"verify {mean(regret(i, 'verify') for i in reliable):.2f}"),
        "C4": (min(sens.values(), default=0) >= 20 and cross_invariance >= sum(sens.values()),
               ", ".join(f"{k} {v}" for k, v in sorted(sens.items())) + f"; cross-act invariance {cross_invariance}"),
        "C5": (min(cues.values()) >= 0.6 * best_const,
               f"best cue {min(cues.values()):.2f} vs 0.6 x best constant {0.6 * best_const:.2f}"),
        "C6": (label_oracle >= 1.5, f"act-label oracle {label_oracle:.2f} ({label_map})"),
    }
    lines = [f"Dev instances: {n}. Regex act-keyword accuracy {keyword_accuracy:.1%}.", "",
             "| Criterion | Pass | Value |", "|---|---|---|"]
    lines += [f"| {k} | {'yes' if ok else 'NO'} | {v} |" for k, (ok, v) in checks.items()]
    lines += ["", "| Policy (no LLM) | Mean regret | Share of best constant |", "|---|---:|---:|"]
    lines += [f"| always_{c} | {v:.2f} | {v / best_const:.0%} |" for c, v in const.items()]
    lines += [f"| {k} | {v:.2f} | {v / best_const:.0%} |" for k, v in {**cues, **descriptive}.items()]
    lines += [f"| act-label oracle (true act -> best class for that act) | {label_oracle:.2f} | "
              f"{label_oracle / best_const:.0%} |"]
    return checks, "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "decision")
    args = parser.parse_args()
    bases = {b.id: b for b in load_jsonl(args.data / "bases.jsonl", BaseScenario)}
    items = load_jsonl(args.data / "instances_dev.jsonl", Instance)
    _, report = evaluate(items, bases)
    print(report)


if __name__ == "__main__":
    main()
