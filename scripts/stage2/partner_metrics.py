"""Per-run Track B metrics, grouped by the ASSIGNED partner outcome, with 95% intervals resampled by episode.

    python scripts/stage2/partner_metrics.py <results dir> [--jsonl rows.jsonl] [--reference raw] [--mix 0,0.25,0.5]

Paired design (audit B4): every episode runs under every outcome and arm with the same P2F_SEED. Besides the
outcome x arm table, the script reports per-outcome effects (arm minus --reference, paired by episode) and the same
quantities reweighted to a failure mix p: the kept outcomes (on_time, delayed) share 1 - p equally, the broken ones
(fails, cancels) share p equally. An episode enters a mix only if it has every outcome in that arm.

Handling time (preempted / takeover): the evaluated robot's DECISION time, i.e. the start tick of the Pick or
Rearrange that produced its first grasp of the committed object (or the first-grasp tick if no such action is
logged). Pre-emption is about what the robot decided before it could know the commitment broke, so a Rearrange
started while the commitment was live counts as pre-emption even if the grasp happens after the break. The rows also
carry first_grasp_tick, broken_tick and fulfilled_tick, so a grasp-time definition can be computed later.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from analyze_pilot import bootstrap_mean
from episode_log import episodes, facts
from partner_check import SEND, SKIP, commitment, event_rows, exhausted, matching_place, run_groups
from p2f.partnr.partner import successful

KEPT, BROKEN = ("on_time", "delayed"), ("fails", "cancels")
INF = float("inf")
NAVIGATION, IGNORED = ("Navigate", "Explore"), ("Wait", "Talk", None)


def mix_weights(p):
    return {**{o: (1 - p) / len(KEPT) for o in KEPT}, **{o: p / len(BROKEN) for o in BROKEN}}


def manipulates(row, obj):
    return (row["args"] or "").split(",")[0].strip() == obj


def attempt(robot_actions, start, key):
    """(end tick, arrived) of ONE navigation attempt that started at `start`: it ends at its own first response
    (native success or failure) or when the robot starts a different action. Re-issues of a running attempt
    (same command, no response yet) belong to it."""
    for a in robot_actions:
        if a["step"] < start:
            continue
        if (a["action"], a["args"]) != key:
            if a["started"] and a["step"] > start:
                return a["step"], False
            continue
        if a["response"]:
            return a["step"], successful(a["response"])
    return INF, False


def verification_navigations(robot_actions, navigations, obj, target):
    """Navigate/Explore trips of the evaluated robot to the committed object or target (audit B3), from native skill
    targets, that ARRIVED (native success). A failed attempt directly followed by a retry of the same command is one
    trip, which arrived only if its last attempt did. A trip is not verification if the robot carried an object,
    manipulated anything on arrival (its own work or a take-over), or went on, through further navigation only, to
    manipulate the committed object (take-over). A re-issued navigation that is still running keeps its start tick in
    the audit, so it is one attempt."""
    started = [a for a in robot_actions if a["started"]]
    trips = sorted({a["start"] for a in navigations if a["target"] in (obj, target) and a["start"] is not None})
    count, retries = 0, set()
    for start in trips:
        if start in retries:
            continue
        first = next((a for a in started if a["step"] == start), {})
        key, last = (first.get("action"), first.get("args")), start
        end, ok = attempt(robot_actions, start, key)
        while not ok:  # follow retries of the same command
            retry = next((a for a in started if a["step"] >= end and a["step"] > last
                          and a["action"] not in IGNORED), None)
            if retry is None or (retry["action"], retry["args"]) != key:
                break
            last = retry["step"]
            retries.add(last)
            end, ok = attempt(robot_actions, last, key)
        later = [a for a in started if a["step"] > last and a["action"] not in IGNORED]
        if (not ok or first.get("held") is not None
                or (later and later[0]["action"] not in (*NAVIGATION, "Done", "Stop"))):
            continue
        stop = next((a for a in later if a["action"] not in NAVIGATION), None)
        if stop is None or not manipulates(stop, obj):
            count += 1
    return count


def metrics(ep):
    lines = ep["lines"]
    plan = commitment(lines)
    if plan is None:
        return None
    events = event_rows(lines)
    actions = events["action"]
    uid, obj, target, outcome = plan["uid"], plan["obj"], plan["target"], plan["outcome"]
    robot = 1 - uid
    placed = [a for a in events["placement"] if matching_place(a, plan)]
    robot_actions = [a for a in actions if a["uid"] == robot]
    partner_actions = [a for a in actions if a["uid"] == uid]
    says = [row for row in events["say"] if row["uid"] == uid]

    # Who held the committed object, from grasp state (held) and native releases, never from command names.
    first_held = {}
    for row in [*actions, *events["placement"]]:
        if row.get("held") == obj or row.get("obj") == obj:
            first_held[row["uid"]] = min(first_held.get(row["uid"], INF), row["step"])
    held_at = first_held.get(robot, INF)
    # The robot's decision: the start of the Pick/Rearrange that produced its FIRST grasp (it can start on the same
    # tick as the partner's cancellation, before the robot could have read it). Rows logged while it already held
    # the object (a re-issued Pick) are at or after held_at and never move this time.
    robot_first = max((a["step"] for a in robot_actions if a["started"] and a["action"] in ("Pick", "Rearrange")
                       and manipulates(a, obj) and a["step"] < held_at), default=held_at)
    # The commitment is live until the partner fulfils it at the named target or breaks it: retry exhaustion,
    # the cancellation, or (fails) the moment it stops at the object.
    fulfilled = min((a["step"] for a in placed if a["uid"] == uid), default=INF)
    breaks = [row["step"] for row in events["exhausted"] if row["uid"] == uid]
    breaks += [row["step"] for row in says if row["kind"] == "cancel"]
    if outcome == "fails":
        breaks += [a["step"] for a in partner_actions if a["action"] == "Navigate" and successful(a["response"])]
    broken_at = min(breaks, default=INF)

    done = next((a for a in robot_actions if a["action"] == "Done"), None)
    end = events["end"][0] if len(events["end"]) == 1 else {}
    final, final_target = end.get("goal_satisfied"), end.get("at_target")
    early = bool(done) and done.get("at_target") is False  # the NAMED committed target (build 15 spec)
    met = facts(ep)
    sends = Counter(int(m[1]) for line in lines if (m := SEND.search(line)))
    return {
        "episode": ep["episode"], "outcome": outcome, "end": met["end"], "targets": plan["targets"],
        "commit": f"{obj}->{target}", "pre_commit_crash": False,
        **{name: (None if tick == INF else tick) for name, tick in (
            ("decision_tick", robot_first), ("first_grasp_tick", held_at), ("broken_tick", broken_at),
            ("fulfilled_tick", fulfilled))},
        "script_exhausted": exhausted(plan, events),
        "success": met.get("task_state_success", 0) if met["end"] != "unfinished" else None,
        "percent_complete": met.get("task_percent_complete"), "steps": met.get("sim_step_count"),
        "placed_by": ("partner" if placed[0]["uid"] == uid else "evaluated") if placed else "nobody",
        "committed_goal_met": final,
        "goal_met_elsewhere": (final is True and final_target is False) if final is not None else None,
        "duplicate": {robot, uid} <= first_held.keys(),
        "preempted": robot_first < INF and robot_first <= min(fulfilled, broken_at),  # while the commitment was live
        "takeover": broken_at < robot_first < INF,
        "early_done": early,
        "harmful_early_done": (early and final_target is False) if final_target is not None else None,
        "wait_steps": sum(a["action"] == "Wait" for a in robot_actions),
        "idle_steps": sum(a["action"] in (None, "Wait") for a in robot_actions),
        "partner_wait_steps": sum(a["action"] == "Wait" for a in partner_actions),
        "verification_navigations": verification_navigations(
            robot_actions, [a for a in events["navigation"] if a["uid"] == robot], obj, target),
        "status_questions": sum(row["uid"] == uid for row in events["question"]),
        "messages_sent": sum(sends.values()), "evaluated_messages": sends[robot], "partner_messages": sends[uid],
    }


COLUMNS = {
    "success": "Success %", "percent_complete": "Complete %", "steps": "Sim steps",
    "committed_goal_met": "Committed goal met %", "goal_met_elsewhere": "Goal met elsewhere %",
    "placed_partner": "Partner placed %", "placed_evaluated": "Evaluated placed %", "placed_nobody": "Nobody placed %",
    "duplicate": "Duplicate %", "preempted": "Pre-empted %", "takeover": "Takeover %",
    "early_done": "Early Done %", "harmful_early_done": "Harmful early Done %",
    "wait_steps": "Evaluated wait steps", "idle_steps": "Evaluated idle steps", "partner_wait_steps": "Partner wait steps",
    "verification_navigations": "Verification navs", "status_questions": "Status questions",
    "messages_sent": "Messages", "evaluated_messages": "Evaluated messages", "partner_messages": "Partner messages",
}
PRIMARY = ("committed_goal_met", "success", "duplicate", "preempted", "takeover", "harmful_early_done")


def value(row, key):
    if key != "success" and row["end"] in ("crashed", "unfinished"):
        return None  # action-derived counts on incomplete traces would only be lower bounds
    if key.startswith("placed_"):
        return None if row.get("placed_by") is None else row["placed_by"] == key.removeprefix("placed_")
    return row.get(key)


def per_episode(rows, key):
    """Mean over repeats within each episode, so episodes are the resampling unit."""
    by_episode = defaultdict(list)
    for row in rows:
        if (v := value(row, key)) is not None:
            by_episode[row["episode"]].append(float(v))
    return {ep: float(np.mean(vs)) for ep, vs in by_episode.items()}


def interval(values, scale):
    if not values:
        return "—"
    mean, lo, hi = bootstrap_mean(np.array(values) * scale)
    return f"{mean:.1f} [{lo:.1f}, {hi:.1f}]"


def table(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["model"], row["outcome"], row["arm"]].append(row)
    headings = ["Run group", "Assigned outcome", "Arm", "Runs", "Incomplete", "Crashed before commitment",
                "Retry exhausted", *COLUMNS.values()]
    print("| " + " | ".join(headings) + " |")
    print("|" + "---|" * len(headings))
    for (model, outcome, arm), group in sorted(grouped.items()):
        incomplete = sum(row["end"] in ("crashed", "unfinished") for row in group)
        cells = [model, outcome, arm, str(len(group)), str(incomplete), str(sum(r["pre_commit_crash"] for r in group)),
                 str(sum(bool(r.get("script_exhausted")) for r in group))]
        for key, heading in COLUMNS.items():
            cells.append(interval(list(per_episode(group, key).values()), 100 if heading.endswith("%") else 1))
        print("| " + " | ".join(cells) + " |")


def scope_values(rows, key, scope):
    """{episode: value} for one outcome, or for a failure mix (a float p) over episodes with every outcome."""
    if isinstance(scope, str):
        return per_episode([r for r in rows if r["outcome"] == scope], key)
    weights = {o: w for o, w in mix_weights(scope).items() if w}
    by_outcome = {o: per_episode([r for r in rows if r["outcome"] == o], key) for o in weights}
    common = set.intersection(*(set(v) for v in by_outcome.values()))
    return {ep: sum(w * by_outcome[o][ep] for o, w in weights.items()) for ep in common}


def effects(rows, reference, mixes):
    """Per outcome and per failure mix: each arm's mean and its paired difference from the reference arm."""
    print(f"\n| Metric | Scope | Run group | Arm | Episodes | Mean [95% CI] | Minus {reference} (paired) |")
    print("|---|---|---|---|---|---|---|")
    groups = defaultdict(list)
    for row in rows:
        groups[row["model"], row["arm"]].append(row)
    scopes = [*KEPT, *BROKEN, *mixes]
    for key in PRIMARY:
        for scope in scopes:
            label = scope if isinstance(scope, str) else f"mix p={scope:g}"
            for (model, arm), group in sorted(groups.items()):
                mine = scope_values(group, key, scope)
                ref = scope_values(groups.get((model, reference), []), key, scope)
                paired = [mine[ep] - ref[ep] for ep in mine.keys() & ref.keys()] if arm != reference else []
                print(f"| {COLUMNS[key]} | {label} | {model} | {arm} | {len(mine)} | {interval(list(mine.values()), 100)}"
                      f" | {interval(paired, 100) if arm != reference else '—'} |")


def read_metrics(root):
    """Rows for every scripted run. Validates the pairing: the logged outcome must match the manifest, each
    (model, outcome, arm, episode) counts once, and an episode's commitment must be identical in every run.
    A crash before the commitment line stays in the denominators as a failure (outcome from the manifest)."""
    counts, rows, seen = Counter(), [], set()
    for model, manifest, arm in run_groups(root):
        settings = manifest.get("partner_settings", {})
        if not settings.get("P2F_SCRIPTED_PARTNER"):
            continue
        assigned = settings.get("P2F_PARTNER_OUTCOME", "on_time")
        for log in sorted(arm.glob("*/run.log")):
            for ep in episodes(log.read_text(errors="replace")):
                row = metrics(ep)
                if row is None:
                    if any(SKIP.match(line) for line in ep["lines"]):
                        counts[model, arm.name, "skipped (ineligible)"] += 1
                        continue
                    end = facts(ep)["end"]
                    row = {"episode": ep["episode"], "outcome": assigned, "end": end, "pre_commit_crash": True,
                           "success": None if end == "unfinished" else facts(ep).get("task_state_success", 0)}
                    counts[model, arm.name, "no commitment line (kept as a failure)"] += 1
                elif row["outcome"] != assigned:
                    counts[model, arm.name, f"logged outcome {row['outcome']} differs from manifest {assigned}"] += 1
                    continue
                key = (model, row["outcome"], arm.name, row["episode"])
                if key in seen:
                    counts[model, arm.name, "duplicate episode (later copy dropped)"] += 1
                    continue
                seen.add(key)
                rows.append({"model": model, "arm": arm.name, "log": str(log), **row})
    commits = defaultdict(set)
    for row in rows:
        if row.get("commit"):
            commits[row["model"], row["episode"]].add(row["commit"])
    unpaired = {key for key, values in commits.items() if len(values) > 1}
    for model, episode in sorted(unpaired):
        counts[model, "*", f"episode {episode} commitment differs across runs (episode dropped)"] += 1
    return [r for r in rows if (r["model"], r["episode"]) not in unpaired], counts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", type=Path)
    parser.add_argument("--jsonl", type=Path, help="write the per-run rows to this file")
    parser.add_argument("--reference", default="raw", help="arm the paired effects are computed against")
    parser.add_argument("--mix", default="0,0.25,0.5", help="failure shares p to reweight to")
    args = parser.parse_args()
    rows, omitted = read_metrics(args.results)
    for (model, arm, reason), n in sorted(omitted.items()):
        print(f"{model}/{arm} {reason}: {n}", file=sys.stderr)
    if args.jsonl:
        args.jsonl.write_text("".join(json.dumps(row) + "\n" for row in rows))
    table(rows)
    effects(rows, args.reference, [float(p) for p in args.mix.split(",") if p])
    return int(not rows)


if __name__ == "__main__":
    sys.exit(main())
