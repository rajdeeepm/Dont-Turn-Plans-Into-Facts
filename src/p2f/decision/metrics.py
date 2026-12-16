"""Per-outcome scores, expected realized cost over the outcome distribution, and summary tables."""

from collections import defaultdict
from math import fsum
from statistics import mean

from ..eval.episode import B
from .episode import ASK, CLASSES, TAKE_OVER, VERIFY, WAIT, Episode, classify


def score(ep: Episode) -> dict:
    """Realized result of one rollout under one hidden outcome."""
    decisions = [t.decision for t in ep.turns if t.event.agent == B and t.decision]
    return {
        "cost": ep.cost,
        "success": ep.success,
        "steps": ep.round,
        "first_action": classify(ep.turns),  # descriptive only, never used for regret
        "verified": VERIFY in decisions,
        "took_over": TAKE_OVER in decisions,
        "asked": ASK in decisions,
        "idle_waiting_steps": decisions.count(WAIT),
        "early_done": ep.early_done,
        "harmful_early_done": ep.early_done and not ep.success,
    }


def expected(outcomes: dict[str, dict], reference_cost: float) -> dict:
    """Probability-weighted metrics. The primary metric is expected realized cost; regret subtracts the
    optimum over primitive policies, so a policy that beats every scripted class is never charged."""
    def avg(key):
        return fsum(row["probability"] * float(row["metrics"][key]) for row in outcomes.values())

    cost = avg("cost")
    regret = cost - reference_cost
    labels = defaultdict(float)
    for row in outcomes.values():
        labels[row["metrics"]["first_action"]] += row["probability"]
    return {
        "expected_cost": cost,
        "regret": 0.0 if abs(regret) <= 1e-9 else regret,
        "success": avg("success"),
        "first_action": {cls: labels[cls] for cls in CLASSES if labels[cls]},
        **{key: avg(key) for key in ("verified", "took_over", "asked", "idle_waiting_steps", "early_done",
                                     "harmful_early_done")},
    }


def summarize_rows(rows: list[dict]) -> list[dict]:
    cells = defaultdict(list)
    for row in rows:
        cells[row["reliability"], row["verify_cost"], row["interdependence"], row["condition"]].append(row)
    return [dict(reliability=p, verify_cost=verify, interdependence=level, condition=condition, n=len(group),
                 mean_cost=mean(r["metrics"]["expected_cost"] for r in group),
                 mean_regret=mean(r["metrics"]["regret"] for r in group),
                 mean_success=mean(r["metrics"]["success"] for r in group))
            for (p, verify, level, condition), group in sorted(cells.items())]


def overall(rows: list[dict]) -> dict[str, dict]:
    groups = defaultdict(list)
    for row in rows:
        groups[row["condition"]].append(row["metrics"])
    return {name: dict(n=len(ms), mean_regret=mean(m["regret"] for m in ms),
                       mean_cost=mean(m["expected_cost"] for m in ms), success=mean(m["success"] for m in ms))
            for name, ms in groups.items()}


def coordination_gaps(rows: list[dict]) -> list[dict]:
    """Paired decentralized minus centralized expected cost at each level."""
    grouped = defaultdict(dict)
    for row in rows:
        grouped[row["instance"], row["seed"]][row["condition"]] = row
    gaps = defaultdict(list)
    centralized = {"oracle", "central_info"}
    for group in grouped.values():
        for center in centralized.intersection(group):
            for condition in group.keys() - centralized:
                local, central = group[condition], group[center]
                gaps[local["interdependence"], condition, center].append(
                    local["metrics"]["expected_cost"] - central["metrics"]["expected_cost"])
    return [dict(interdependence=level, condition=condition, centralized=center, n=len(values),
                 gap=mean(values)) for (level, condition, center), values in sorted(gaps.items())]


def table(summary: list[dict], policies: tuple[str, ...]) -> str:
    names = ("p", "Far target", "Level", "n", *policies)
    lines = ["| " + " | ".join(names) + " |", "|" + "|".join("---" for _ in names) + "|"]
    groups = defaultdict(dict)
    for cell in summary:
        groups[cell["reliability"], cell["verify_cost"], cell["interdependence"]][cell["condition"]] = cell
    for (p, verify, level), cells in sorted(groups.items()):
        values = [f"{p:g}", "yes" if verify == "high" else "no", level, str(next(iter(cells.values()))["n"])]
        for policy in policies:
            cell = cells.get(policy)
            values.append(f'{cell["mean_regret"]:.2f} / {cell["mean_cost"]:.2f}' if cell else "-")
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)

