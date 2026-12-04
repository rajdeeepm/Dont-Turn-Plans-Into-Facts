"""Roadmap Stage 1: decision-level traces of paired PARTNR-Dialog episodes (runs on the DL box; reads the Dec 3 results).

For each (model, episode) it reads both agents' traces in the two runs of plain history (raw, raw2) and of the full method
(full, full2) and writes one record per decision: step, agent, new messages, thought, action, result, the objects line,
plus the episode outcome. It also finds the first decision after the opening talk where plain and full differ in ACTION
(not wording), per agent, for run 1 and run 2.

    python3 forensics.py <results dir> <pairs.json> <out dir>
pairs.json: [[model, episode, label], ...]. Writes <out>/<model>_<episode>.json and <out>/<model>_<episode>.md
(side-by-side, for people to read). Uses no ground truth beyond the outcome the benchmark already reports.
"""
import json
import re
import sys
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;]*m")
RUNS = {"plain 1": "raw", "plain 2": "raw2", "full 1": "full", "full 2": "full2", "advice 1": "advice", "advice 2": "advice2",
        "evu 1": "evu", "evu 2": "evu2"}


def chunk_dir(root: Path, model: str, cond: str, ep: int) -> Path:
    for d in (root / model / cond).iterdir():
        a, b = map(int, d.name.split("-"))
        if a <= ep < b:
            return d
    raise FileNotFoundError(f"{model} {cond} {ep}")


def decisions(text: str) -> list[dict]:
    """Split a LLawCo trace into decisions: [{step, messages, thought, action, result, objects}]."""
    out, msgs, step = [], [], 0
    blocks = re.split(r"\n(?=Thought: )", "\n" + ANSI.sub("", text))
    for b in blocks:
        for m in re.finditer(r"Step (\d+), (task giver|task receiver):\"+(.*?)\"+\s*$", b, re.M | re.S):
            msgs.append(f"step {m[1]} {m[2]}: {' '.join(m[3].split())[:300]}")
        if not b.startswith("Thought: "):
            continue
        cur = re.findall(r"Current step is (\d+)", b)
        lines = b.split("\n")
        act_i = next((i for i, l in enumerate(lines) if re.match(r"^[A-Z][A-Za-z]*\[.*\]?$", l.strip())), None)
        thought = " ".join(" ".join(lines[: act_i if act_i is not None else 1]).replace("Thought:", "").split())
        action = lines[act_i].strip() if act_i is not None else ""
        res = re.search(r"Result: (.*)", b)
        objs = re.search(r"Objects: (.*?)(?:\n\n|\nCurrent step)", b, re.S)
        out.append({"step": int(cur[0]) if cur else step, "messages": msgs, "thought": thought[:600], "action": action[:200],
                    "result": (res[1] if res else "")[:200], "objects": " | ".join((objs[1] if objs else "").split("\n"))[:400]})
        msgs = []
        if cur:
            step = int(cur[-1])
    return out


def outcome(run_log: Path, ep: int) -> dict:
    text, out, cur = ANSI.sub("", run_log.read_text(errors="replace")), {}, False
    for l in text.splitlines():
        if re.match(rf"Metrics For Run 0 Episode {ep}:", l):
            cur = True
        elif l.startswith("Metrics For Run 0") or l.startswith("Metrics Across"):
            cur = False
        elif cur:
            m = re.match(r"(task_state_success|task_percent_complete|sim_step_count|replanning_count_[01]): ([0-9.]+)", l)
            if m:
                out[m[1]] = float(m[2])
    return out


def first_divergence(a: list[dict], b: list[dict]):
    acts = lambda ds: [d["action"] for d in ds if not d["action"].startswith("Talk[")]  # noqa: E731
    x, y = acts(a), acts(b)
    for i, (p, q) in enumerate(zip(x, y)):
        if p != q:
            return i, p, q
    return (min(len(x), len(y)), None, None) if len(x) != len(y) else None


def main() -> None:
    root, pairs, out = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    for model, ep, label in pairs:
        rec = {"model": model, "episode": ep, "label": label, "runs": {}}
        for name, cond in RUNS.items():
            d = chunk_dir(root, model, cond, ep)
            tr = d / "results/val_mini.json.gz/traces"
            rec["runs"][name] = {"outcome": outcome(d / "run.log", ep), "agents": {}}
            for uid in ("0", "1"):
                f = tr / uid / f"trace-episode_{ep}_0-{uid}.txt"
                rec["runs"][name]["agents"][uid] = decisions(f.read_text(errors="replace")) if f.exists() else []
            task = (tr / "0" / f"trace-episode_{ep}_0-0.txt")
            rec["task"] = task.read_text(errors="replace").splitlines()[0] if task.exists() else ""
        rec["divergence"] = {f"run {k} agent {u}": first_divergence(rec["runs"][f"plain {k}"]["agents"][u],
                                                                    rec["runs"][f"full {k}"]["agents"][u])
                             for k in ("1", "2") for u in ("0", "1")}
        (out / f"{model}_{ep}.json").write_text(json.dumps(rec, indent=1))
        md = [f"# {model} episode {ep}: {label}", "", rec["task"], ""]
        for name, r in rec["runs"].items():
            o = r["outcome"]
            md.append(f"- **{name}**: success {o.get('task_state_success')}, progress {o.get('task_percent_complete')}, "
                      f"sim steps {o.get('sim_step_count')}, replans {o.get('replanning_count_0')}/{o.get('replanning_count_1')}")
        md += ["", "First different action after talking (index, plain, full): " + json.dumps(rec["divergence"]), ""]
        for name in ("plain 1", "full 1"):
            for uid in ("0", "1"):
                md.append(f"## {name}, agent {uid} ({'task receiver' if uid == '0' else 'task giver'})")
                for i, dd in enumerate(rec["runs"][name]["agents"][uid]):
                    for m in dd["messages"]:
                        md.append(f"    > {m}")
                    md.append(f"{i:3d}. step {dd['step']}: **{dd['action']}** -> {dd['result'][:80]}  \n     _{dd['thought'][:240]}_")
                md.append("")
        (out / f"{model}_{ep}.md").write_text("\n".join(md))
        print(model, ep, label, {k: (v[0] if v else None) for k, v in rec["divergence"].items()})


if __name__ == "__main__":
    main()
