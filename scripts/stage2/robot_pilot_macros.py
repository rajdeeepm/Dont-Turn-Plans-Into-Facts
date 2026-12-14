"""Macros for the robot (PARTNR-Dialog) development pilots, read from the committed pilot tables.

    python scripts/stage2/robot_pilot_macros.py   # -> paper/acl/generated/robot_pilot_macros.tex

The pilots themselves ran on dl23 (raw logs stay there); their tables were written by scripts/stage2/analyze_pilot.py
and committed under docs/roadmap/pilots/. This script only copies numbers from those tables, so every robot-pilot
number in the paper points back to one committed line:
    pilot_off_tables.md   thinking off, greedy (Pilot A off + B), Qwen and Gemma, 6 arms
    pilot_on_tables.md    thinking on (Pilot A on)
    pilot_s8_tables.md    Stage 4 oracle test: true vs withheld locations, hint vs none (Qwen)
    pilot_s9_tables.md    decoding test: sampling, thinking off/on, presence penalty 0/1.5 (Qwen)
    plan_prevalence.md    how often partner plans occur, are kept, and are open when the listener stops (plain history)
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PILOTS = ROOT / "docs/roadmap/pilots"
OUT = ROOT / "paper/acl/generated/robot_pilot_macros.tex"
MODEL = {"qwen35_9b": "Qwen", "gemma4_12b": "Gemma"}


def tables(path: Path) -> dict:
    """{(pilot, model): {"success": {arm: str}, "diff": {(arm, ref): str}}} from one pilot-table file."""
    out, key = {}, None
    for line in path.read_text().splitlines():
        m = re.match(r"# Pilot (\S+) / (\S+):", line)
        if m:
            key = (m[1], m[2])
            out[key] = {"success": {}, "diff": {}}
            continue
        if key is None or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        d = re.match(r"(\S+) minus (\S+)$", cells[0])
        if d and len(cells) > 1:
            out[key]["diff"][(d[1], d[2])] = re.match(r"[+-]?\d+\.\d \[[^\]]+\]", cells[1])[0]
        elif len(cells) > 2 and re.fullmatch(r"\d+", cells[1]) and re.fullmatch(r"\d+\.\d", cells[2]):
            out[key]["success"][cells[0]] = cells[2]
    return out


def fmt(diff: str) -> str:
    """'-20.0 [-31.7, -10.0]' -> '$-20.0$ [$-31.7$, $-10.0$]'"""
    return re.sub(r"([+-]?\d+\.\d)", r"$\1$", diff)


def main() -> None:
    T = {}
    for f in ("pilot_off_tables.md", "pilot_on_tables.md", "pilot_s8_tables.md", "pilot_s9_tables.md"):
        T.update(tables(PILOTS / f))
    mac = {}
    # thinking off, greedy: plain-history success and every arm minus plain
    arms = {"full_t": "Ours", "advice_t": "Advice", "evu_t": "Evu", "full_t_o": "OursTrue", "state_o": "TrueLoc"}
    for model, M in MODEL.items():
        t = T[("pilot_s7_off", model)]
        mac[f"RobOffRaw{M}"] = t["success"]["raw"]
        for arm, A in arms.items():
            mac[f"RobOff{A}{M}"] = t["success"][arm]
            mac[f"RobOff{A}Diff{M}"] = fmt(t["diff"][(arm, "raw")])
        t = T[("pilot_s7_on", model)]
        for arm, A in (("full_t", "Ours"), ("advice_t", "Advice")):
            mac[f"RobOn{A}Diff{M}"] = fmt(t["diff"][(arm, "raw")])
    # Stage 4 oracle test (Qwen, greedy): true / withheld locations, with and without hint
    t = T[("view_s8", "qwen35_9b")]
    mac["RobOrRaw"] = t["success"]["raw"]
    for arm, A in (("true_o", "True"), ("truenh_o", "TrueNoHint"), ("mask_o", "Withheld"),
                   ("masknh_o", "WithheldNoHint")):
        mac[f"RobOr{A}Diff"] = fmt(t["diff"][(arm, "raw")])
    mac["RobOrTrueVsWithheld"] = fmt(t["diff"][("true_o", "mask_o")])
    mac["RobOrTrueVsWithheldNoHint"] = fmt(t["diff"][("truenh_o", "masknh_o")])
    # decoding test (Qwen, sampling 0.7/0.8/20): A off, B off + penalty, C on, D on + penalty
    for cfg in "ABCD":
        t = T[(f"pilot_s9_{cfg}", "qwen35_9b")]
        mac[f"RobDec{cfg}Raw"] = t["success"]["raw"]
        mac[f"RobDec{cfg}Ours"] = t["success"]["full_t"]
        mac[f"RobDec{cfg}Diff"] = fmt(t["diff"][("full_t", "raw")])
    # plan prevalence (plain history, thinking off, 60 runs per model)
    rows = {}
    for line in (PILOTS / "plan_prevalence.md").read_text().splitlines():
        cells = [c.strip().strip("*") for c in line.strip("|").split("|")]
        if len(cells) == 3 and cells[0]:
            rows[cells[0]] = cells[1:]
    for i, M in enumerate(("Qwen", "Gemma")):
        mac[f"RobPlans{M}"] = rows["partner plans about named objects"][i].split()[0]
        mac[f"RobPlansKept{M}"] = re.search(r"\((\d+)%\)", rows["kept by the speaker"][i])[1]
        mac[f"RobPlansListener{M}"] = re.search(r"\((\d+)%\)", rows["done by the listener instead"][i])[1]
        mac[f"RobPlansNever{M}"] = re.search(r"\((\d+)%\)", rows["never done by anyone"][i])[1]
        mac[f"RobOpenStop{M}"] = rows["runs where the listener declared Done while a partner plan was still open"][i].split()[0]
        mac[f"RobOpenStopFailed{M}"] = rows["... of which the episode failed"][i]
        mac[f"RobFailedRuns{M}"] = rows["failed runs in total"][i]
    mac["RobFailedRunsBoth"] = str(int(mac["RobFailedRunsQwen"]) + int(mac["RobFailedRunsGemma"]))
    mac["RobOpenStopFailedBoth"] = str(int(mac["RobOpenStopFailedQwen"]) + int(mac["RobOpenStopFailedGemma"]))
    OUT.write_text("".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in sorted(mac.items())))
    print(f"wrote {OUT} ({len(mac)} macros)")


if __name__ == "__main__":
    main()
