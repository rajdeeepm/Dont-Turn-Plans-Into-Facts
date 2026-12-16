"""Report weak-partner competence from audited unscripted PARTNR-Dialog runs."""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from episode_log import episodes, facts
from partner_check import event_rows, run_groups
from commitment_prevalence import instance_plans


def probe(ep, uid):
    events = event_rows(ep["lines"])
    if len(events["goals"]) != 1 or facts(ep)["end"] in ("crashed", "unfinished"):
        return None
    scope = events["goals"][0]
    if not {"instances", "targets"} <= scope.keys():
        return None  # Older logs do not have native placement evidence or instance vocabularies.
    goals = set(scope["objects"])
    actions = events["action"]
    attempts = [a for a in actions if a["uid"] == uid and a["model_action"]]
    placements = events["placement"]
    owners = {}
    for action in placements:
        obj = action["obj"]
        if obj in goals and action["goal_satisfied"]:
            owners.setdefault(obj, action["uid"])
    declared = {}
    tracker = any(line.startswith("[p2f] acts ") for line in ep["lines"])
    for sender, obj, target, relation, line in instance_plans(
            ep["lines"], tracker, set(scope["instances"]), set(scope["targets"])):
        if sender == uid:
            declared.setdefault((obj, target, relation), line)
    kept = sum(any(a["uid"] == uid and a["line"] > line and a["at_target"]
                   and (a["obj"], a["target"]) == (obj, target)
                   and (relation is None or a["relation"] == relation)
                   for a in placements) for (obj, target, relation), line in declared.items())
    return Counter(runs=1, valid=sum(a["valid"] for a in attempts), attempts=len(attempts),
                   partner_placements=sum(owner == uid for owner in owners.values()),
                   placed_goal_objects=len(owners), commitments=len(declared), fulfilled=kept)


def rate(num, denom):
    return num / denom if denom else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--partner-uid", type=int, choices=(0, 1), default=1)
    args = parser.parse_args()
    stats = defaultdict(Counter)
    for _, manifest, arm in run_groups(args.results):
        env = manifest.get("partner_settings", {})
        if not env or env.get("P2F_SCRIPTED_PARTNER"):
            continue
        model = env.get(f"P2F_MODEL_AGENT{args.partner_uid}", manifest["model"])
        for log in sorted(arm.glob("*/run.log")):
            for ep in episodes(log.read_text(errors="replace")):
                used = [r["model"] for r in event_rows(ep["lines"])["llm"]
                        if r["uid"] == args.partner_uid and r["kind"] == "planner"]
                result = probe(ep, args.partner_uid) if used == [model] else None
                stats[model].update(result if result is not None else {"unverified_runs": 1})
    for model, c in sorted(stats.items()):
        print(json.dumps(dict(model=model, **c, valid_action_rate=rate(c["valid"], c["attempts"]),
                              task_competence=rate(c["partner_placements"], c["placed_goal_objects"]),
                              commitments_per_run=rate(c["commitments"], c["runs"]),
                              fulfilment_rate=rate(c["fulfilled"], c["commitments"]))))
    return int(not any(c["runs"] for c in stats.values()))


if __name__ == "__main__":
    sys.exit(main())
