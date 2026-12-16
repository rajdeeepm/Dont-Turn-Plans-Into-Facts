"""Per-episode facts from a planner_demo run.log (roadmap Stage 0): outcome, termination reason and counters.

Termination reason, in order: crashed (skipped by planner_demo) | success | step cap (the runner printed "Max episode
steps reached", or sim_step_count >= 20000) | replanning cap (an agent's counter passed replanning_threshold, or the
Stage 0 '[p2f] stop ... reason=replanning cap' line) | both Done (both agents stopped with Done, task incomplete).
Counters: messages delivered to prompts, talk blocks, action blocks, answers cut off by max_tokens, answers with no
usable action ('Tool "..." not found'), parser errors / empty parses / cut-offs, world-graph updates skipped, objects
without a parent, rooms explored (negative evidence).

    python3 episode_log.py run.log [...]  -> one JSON line per episode
"""
import json
import re
import sys

ANSI = re.compile(r"\x1b\[[0-9;]*m")
CAP, STEPS = 50, 20000
COUNT = { "talk_blocks": r"\[p2f\] talk block", "action_blocks": r"\[p2f\] full block",
         "llm_cut_off": r"\[p2f\] llm cut off", "no_action": r'^Result: Tool ".*" not found|can not be parsed', "parse_error": r"\[p2f\] parse error",
         "parse_empty": r"\[p2f\] parse empty", "parse_cut_off": r"\[p2f\] parse cut off",
         "graph_skipped": r"\[p2f\] graph-skip", "malformed_event": r"\[p2f\] malformed speech event", "no_parent": r"\[p2f\] no parent", "explored": r"\[p2f\] explored"}


def episodes(text: str) -> list[dict]:
    out, cur = [], None
    for line in ANSI.sub("", text).splitlines():
        m = re.match(r"^Episode (\d+)$", line.strip())
        if m:
            cur = {"episode": int(m[1]), "lines": []}
            out.append(cur)
            continue
        m = re.search(r"Skipping evaluating episode: (\d+)", line)
        if m:
            if cur is None or cur["episode"] != int(m[1]):
                cur = {"episode": int(m[1]), "lines": []}
                out.append(cur)
            cur["crashed"] = True
            continue
        if cur is not None:
            cur["lines"].append(line)
    return out


def facts(ep: dict) -> dict:
    lines, r = ep["lines"], {"episode": ep["episode"]}
    met = {}
    # A crashed episode prints no metrics of its own. If it was the last of its chunk, the lines that follow are the
    # chunk's aggregate ("Metrics For Run 0:", "Metrics Across All Runs:"), which must not become its score.
    for l in ([] if ep.get("crashed") else lines):
        m = re.match(r"^(task_percent_complete|task_state_success|sim_step_count|replanning_count_[01]): ([0-9.]+)", l)
        if m and m[1] not in met:
            met[m[1]] = float(m[2])
    r.update(met)
    stops = {}  # uid -> (done, cap) from the Stage 0 '[p2f] stop' lines (first stop per agent)
    for l in lines:
        m = re.search(r"\[p2f\] stop uid=(\d+) step=\d+ done=(True|False) cap=(True|False)", l)
        if m and m[1] not in stops:
            stops[m[1]] = (m[2] == "True", m[3] == "True")
    if ep.get("crashed"):
        r["end"] = "crashed"
    elif "task_state_success" not in met:
        r["end"] = "unfinished"  # no metrics block: killed, timed out, or log cut
    elif met["task_state_success"] == 1:
        r["end"] = "success"
    elif any("Max episode steps reached" in l for l in lines) or met.get("sim_step_count", 0) >= STEPS:
        r["end"] = "step cap"
    elif len(stops) == 2 and all(d for d, _ in stops.values()):
        r["end"] = "both Done"
    elif stops and any(c and not d for d, c in stops.values()):
        r["end"] = "replanning cap"
    else:
        r["end"] = "unclear"  # pre-Stage-0 logs (no stop lines): read the counters, do not guess
    r["stops"] = {u: {"done": d, "cap": c} for u, (d, c) in stops.items()}
    acts = {}  # uid -> executed high-level actions (Talk excluded), for loop counting
    for l in lines:
        m = re.search(r"Now Executing: \{(\d+): \('(\w*)', (.*?)\)\}", l)
        if m and m[2] != "Talk":
            acts.setdefault(m[1], []).append((m[2], m[3]))
    best = 0
    for seq in acts.values():
        cur = 0
        for i, x in enumerate(seq):
            cur = cur + 1 if i and x == seq[i - 1] else 1
            best = max(best, cur)
    r["longest_repeat"] = best
    r["loop10"] = best >= 10
    r["delivered_lines"] = sum(int(m[1]) for l in lines for m in [re.search(r"\[p2f\] delivered .* lines=(\d+)", l)] if m)
    for k, pat in COUNT.items():
        r[k] = sum(bool(re.search(pat, l)) for l in lines)
    return r


if __name__ == "__main__":
    for f in sys.argv[1:]:
        for ep in episodes(open(f, errors="replace").read()):
            print(json.dumps({"log": f, **facts(ep)}))
