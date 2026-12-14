"""Items for the human failure labels and the manual prevalence check (Dec 10; guide: annotations/failure_labels_guide.md).

    PYTHONPATH=<repo>/src python3 failure_items.py OUT_DIR PILOT_DIR[:arm,arm] [PILOT_DIR[:arms] ...]

Set A (prevalence check; FIRST pilot dir only, = the run set behind plan_prevalence.md): every plain-history ('raw*') run in which a robot declared Done while a plan its partner
announced was still open (same rule as commitment_prevalence.py), successful or not.
Set B (failure labels): a seeded random sample of up to 100 FAILED runs from all given arms, half per model where
possible. Items show only the task, messages, executed actions and their results, and the final outcome: never the
arm, model, or any of our blocks/tracker lines. Set C: successful runs from non-plain arms, as many as Set A's
successes, so an item's outcome does not reveal its arm (audit opus_check_01, section 4). Writes OUT_DIR/items.json (for annotators) and OUT_DIR/item_map.json
(PRIVATE: item -> run; gitignored, never show to annotators or commit).
"""
import ast
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commitment_prevalence import ACT, plans  # noqa: E402
from episode_log import ANSI, episodes, facts  # noqa: E402
from p2f.partnr.full_belief import name_matches  # noqa: E402

WHO = {"0": "Robot A", "1": "Robot B"}


def open_plan_stop(lines) -> bool:
    """A listener declared Done while a partner plan to move a named object was not yet carried out by anyone."""
    tracker = any(l.startswith("[p2f] acts ") for l in lines)
    placed = []
    for i, l in enumerate(lines):
        m = ACT.search(l)
        if m and m[2] == "Place":
            res = next((x for x in lines[i + 1:i + 60] if x.startswith("Result:") or "Now Executing" in x), "")
            if "Successful" in res:
                placed.append((m[3].split(",")[0].strip(), i))
    stops = {m[1]: i for i, l in enumerate(lines) if (m := re.match(r"\[p2f\] stop uid=(\d) step=\d+ done=True", l))}
    for uid, obj, i in plans(lines, tracker):
        listener = "0" if uid == "1" else "1"
        done = [j for o, j in placed if j > i and name_matches(o, obj.lower())]
        if listener in stops and stops[listener] > i and not any(j < stops[listener] for j in done):
            return True
    return False


RES = re.compile(r"agent_uid=(\d+): high_level_action=(\(.*?\)), action_response=(.*)$")
SENT = re.compile(r"\[p2f\] speech sent from=agent_(\d+) sha=\w+ text=(.*)$")


def timeline(lines) -> dict:
    """Messages ('[p2f] speech sent', listening fillers dropped), executed actions with their result (the simulator's own
    per-robot log line) and Done declarations, in log order."""
    instr = ""
    for i, l in enumerate(lines):
        if l.strip() == "Instruction:":
            instr = " ".join(x.strip() for x in lines[i + 1:i + 4] if x.strip() and not x.startswith("["))
            break
    steps = []
    for l in lines:
        m = re.search(r"\[p2f\] stop uid=(\d) step=(\d+) done=True", l)
        if m:
            steps.append(f"{WHO.get(m[1], m[1])} declares Done (step {m[2]})")
            continue
        m = SENT.search(l)
        if m:
            try:
                text = str(ast.literal_eval(m[2])).strip().strip('"').strip()
            except (ValueError, SyntaxError):
                text = m[2].strip("'\"")
            if text and text != "I am listening.":
                steps.append(f'{WHO.get(m[1], m[1])} says: "{text}"')
            continue
        m = RES.search(l)
        if m:
            try:
                act = ast.literal_eval(m[2])
                res = str(ast.literal_eval(m[3]))
            except (ValueError, SyntaxError):
                continue
            if act[0] == "Talk":
                continue
            arg = ", ".join(str(a) for a in act[1:] if a not in (None, ""))
            steps.append(f"{WHO.get(m[1], m[1])}: {act[0]}[{arg}] -> {res.strip() or '(no result text)'}")
    return {"task": instr, "timeline": steps}


def main() -> None:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    runs = []  # (model, arm, chunk, episode, lines, failed)
    for spec in sys.argv[2:]:
        d, _, arms = spec.partition(":")
        for model_dir in sorted(p for p in Path(d).iterdir() if p.is_dir()):
            for arm_dir in sorted(p for p in model_dir.iterdir() if p.is_dir()):
                if arms and arm_dir.name not in arms.split(","):
                    continue
                for f in sorted(arm_dir.glob("*/run.log")):
                    for e in episodes(ANSI.sub("", f.read_text(errors="replace"))):
                        fa = facts(e)
                        if fa.get("end") in ("crashed", "unfinished"):
                            continue
                        runs.append((model_dir.name, arm_dir.name, f.parent.name, e["episode"], e["lines"],
                                     fa.get("task_state_success") != 1.0, str(Path(d).name)))
    rng = random.Random(20261210)
    first = Path(sys.argv[2].partition(":")[0]).name
    set_a = [r for r in runs if r[6] == first and r[1].startswith("raw") and open_plan_stop(r[4])]
    failed = [r for r in runs if r[5]]
    by_model = {}
    for r in failed:
        by_model.setdefault(r[0], []).append(r)
    set_b = []
    for rs in by_model.values():
        rng.shuffle(rs)
        set_b += rs[:100 // max(1, len(by_model))]
    # Set C (blinding filler): successful runs from NON-plain arms, as many as Set A's successes, so that
    # "succeeded" does not reveal the arm (all Set A runs are plain history). Q2 only; not analysed as Set A.
    n_ok_a = sum(1 for r in set_a if not r[5])
    ok_other = [r for r in runs if not r[5] and not r[1].startswith("raw")]
    rng.shuffle(ok_other)
    set_c = ok_other[:n_ok_a]
    chosen = {id(r): r for r in set_a + set_b + set_c}
    order = list(chosen.values())
    rng.shuffle(order)
    items, imap = [], {}
    for k, r in enumerate(order, 1):
        iid = f"f{k:03d}"
        tl = timeline(r[4])
        items.append({"id": iid, "task": tl["task"], "timeline": tl["timeline"],
                      "outcome": "failed" if r[5] else "succeeded",
                      "ask_q1": r[5], "ask_q2": True})
        imap[iid] = {"pilot": r[6], "model": r[0], "arm": r[1], "chunk": r[2], "episode": r[3],
                     "set_a_prevalence": r in set_a, "set_b_failure": r in set_b, "set_c_filler": r in set_c}
    (out / "items.json").write_text(json.dumps(items, indent=1))
    (out / "item_map.json").write_text(json.dumps(imap, indent=1))
    print(f"runs read {len(runs)}; failed {len(failed)}; set A (open plan at Done, raw) {len(set_a)}; "
          f"set B (failures) {len(set_b)}; set C (blinding filler) {len(set_c)}; items {len(items)}")


if __name__ == "__main__":
    main()
