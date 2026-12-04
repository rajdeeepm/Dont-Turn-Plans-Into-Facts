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


def main() -> None:
    root, bad = Path(sys.argv[1]), 0
    for cond_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        text = "".join(ANSI.sub("", f.read_text(errors="replace")) for f in sorted(cond_dir.glob("*/run.log")))
        if not cond_dir.name.endswith("_o"):
            leak = sum(("TRUE location" in b or "true state" in b) for b in BLOCK.findall(text))
            bad += leak
            print(f"{cond_dir.name}: ordinary arm, blocks with true-state text: {leak}")
            continue
        checked = mism = 0
        pending = []  # (obj, expected substring) waiting for the next block
        lines = text.split("\n")
        i = 0
        while i < len(lines):
            m = ACT.search(lines[i])
            if m:
                res = next((l for l in lines[i + 1:i + 12] if l.startswith("Result:")), "")
                if "Successful execution" in res:
                    args = [a.strip() for a in m[3].split(",")]
                    pending = [p for p in pending if p[0] != args[0]]  # a newer move of the same object replaces the old one
                    if m[2] == "Place" and len(args) >= 3:
                        pending.append((args[0], args[2], m[1]))
                    elif m[2] == "Pick":
                        pending.append((args[0], "held by", m[1]))
            if lines[i].startswith("[p2f] BLOCK BEGIN") and pending:
                j = lines.index("[p2f] BLOCK END", i) if "[p2f] BLOCK END" in lines[i:] else i
                block = "\n".join(lines[i:j])
                for obj, where, uid in pending:
                    row = next((l for l in block.splitlines() if l.startswith(f"- {obj}:")), None)
                    if row is None:
                        continue  # the block lists only objects it shows; not every block names every object
                    checked += 1
                    if where not in row:
                        mism += 1
                        print(f"  MISMATCH {cond_dir.name}: after agent {uid} {'Place' if where != 'held by' else 'Pick'} "
                              f"{obj} -> {where}: block says {row}")
                pending = [p for p in pending if not any(l.startswith(f"- {p[0]}:") for l in block.splitlines())]
            i += 1
        bad += mism
        print(f"{cond_dir.name}: oracle arm, simulator moves checked against the next block: {checked}, mismatches {mism}")
    print("ORACLE", "OK" if not bad else f"FAILED ({bad})")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
