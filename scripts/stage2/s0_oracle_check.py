"""Stage 2 oracle check on a smoke run (review 03): the true-state blocks must follow the simulator, and ordinary arms must
never see true-state text.

    python3 s0_oracle_check.py <out dir>/<model>
For every '_o' arm: after each successful Place[obj, on|within, furniture, ...] or Pick[obj] by EITHER robot, the next
block shown to ANY robot must list obj at that furniture (Place) or as held (Pick). For every other arm: no block may
contain 'TRUE location' or 'true state'. Prints counts and every mismatch.
"""
import re
import sys
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;]*m")
ACT = re.compile(r"Now Executing: \{(\d+): \('(Place|Pick)', '([^']*)'")
BLOCK = re.compile(r"\[p2f\] BLOCK BEGIN\n(.*?)\n\[p2f\] BLOCK END", re.S)


def _rows(chunk: str) -> dict:
    """object -> normalized location from lines 'obj: loc' or '- obj: loc' (object rows only)."""
    out = {}
    for l in chunk.splitlines():
        m = re.match(r"^(?:- )?([A-Za-z][\w]*_\d+):\s+(.*\S)\s*$", l)
        if m:
            out[m[1]] = " ".join(m[2].split())
    return out


def exact_truth(text: str, all_rows: bool):
    """Each '[p2f] TRUTH' list (the true graph's rows for that robot, logged right before its block) against the block:
    every object row in the block must equal its true row exactly; in state_o every true object must be in the block."""
    n, bad = 0, []
    for m in re.finditer(r"\[p2f\] TRUTH BEGIN\n(.*?)\n\[p2f\] TRUTH END\n\[p2f\] BLOCK BEGIN\n(.*?)\n\[p2f\] BLOCK END", text, re.S):
        truth, block = _rows(m[1]), _rows(m[2])
        for obj, loc in block.items():
            n += 1
            if obj not in truth:
                bad.append(f"{obj}: in block ({loc}) but not in the true graph")
            elif not (loc == truth[obj] or loc.startswith(truth[obj] + ", ")):  # full_t_o adds ", TRUE location (oracle)"
                bad.append(f"{obj}: block says {loc!r}, true graph says {truth[obj]!r}")
        if all_rows:
            bad += [f"{obj}: in the true graph ({loc}) but missing from the block" for obj, loc in truth.items() if obj not in block]
    return n, bad


def main() -> None:
    root, bad = Path(sys.argv[1]), 0
    for cond_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        text = "".join(ANSI.sub("", f.read_text(errors="replace")) for f in sorted(cond_dir.glob("*/run.log")))
        if not cond_dir.name.endswith("_o"):
            leak = sum(("TRUE location" in b or "true state" in b) for b in BLOCK.findall(text))
            bad += leak
            print(f"{cond_dir.name}: ordinary arm, blocks with true-state text: {leak}")
            continue
        if "[p2f] TRUTH BEGIN" in text:  # patch_s0g runs: every block row against the true rows logged with it
            n, bad_rows = exact_truth(text, all_rows=cond_dir.name.startswith("state"))
            for b_ in bad_rows:
                print("  TRUTH MISMATCH", cond_dir.name, b_)
            bad += len(bad_rows)
            print(f"{cond_dir.name}: oracle arm, block rows checked against the true graph: {n}, mismatches {len(bad_rows)}")
        checked = mism = 0
        pending = []  # (obj, expected substring) waiting for the next block
        lines = text.split("\n")
        i = 0
        while i < len(lines):
            m = ACT.search(lines[i])
            if m:
                res = next((l for l in lines[i + 1:i + 200] if l.startswith("Result:") or "Now Executing" in l), "")
                res = res if res.startswith("Result:") else ""  # this action's own result, before the next action
                if "Successful execution" in res:
                    args = [a.strip() for a in m[3].split(",")]
                    pending = [p for p in pending if p[0] != args[0]]  # a newer move of the same object replaces the old one
                    if m[2] == "Place" and len(args) >= 3:
                        # where the simulator says the object ended up (a placed object can fall, e.g. to the floor);
                        # the block may show either the Place target or that observed location (the next observation line can be
                        # another robot's view, so both are accepted), or a floor (a released object can fall off; the true graph then
                        # keeps it on the floor while the robot's own map says the target). A block still showing
                        # the object held, or at its old place, fails
                        hit = next((l for l in lines[i + 1:i + 30]
                                    if l.startswith(f"{args[0]}:") or l.startswith("[p2f] BLOCK BEGIN")), "")
                        obs = hit.split(":", 1)[1].strip().split(" in ")[0] if hit.startswith(f"{args[0]}:") else ""
                        pending.append((args[0], (args[2], "floor_") + ((obs,) if obs and not obs.startswith("held by") else ()), m[1]))
                    elif m[2] == "Pick":
                        pending.append((args[0], ("held by",), m[1]))
            if lines[i].startswith("[p2f] BLOCK BEGIN") and pending:
                j = lines.index("[p2f] BLOCK END", i) if "[p2f] BLOCK END" in lines[i:] else i
                block = "\n".join(lines[i:j])
                for obj, where, uid in pending:
                    row = next((l for l in block.splitlines() if l.startswith(f"- {obj}:")), None)
                    if row is None:
                        continue  # the block lists only objects it shows; not every block names every object
                    checked += 1
                    if not any(w in row for w in where):
                        mism += 1
                        print(f"  MISMATCH {cond_dir.name}: after agent {uid} {'Pick' if where == ('held by',) else 'Place'} "
                              f"{obj} -> {where}: block says {row}")
                pending = [p for p in pending if not any(l.startswith(f"- {p[0]}:") for l in block.splitlines())]
            i += 1
        bad += mism
        print(f"{cond_dir.name}: oracle arm, simulator moves checked against the next block: {checked}, mismatches {mism}")
    print("ORACLE", "OK" if not bad else f"FAILED ({bad})")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
