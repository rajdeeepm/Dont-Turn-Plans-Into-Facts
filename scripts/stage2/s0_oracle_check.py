"""Check logged oracle rows and simulator move evidence: s0_oracle_check.py <model dir>."""
import re
import sys
from pathlib import Path

from episode_log import ANSI, episodes

ACT = re.compile(r"Now Executing: \{([01]): \('(Place|Pick)', '([^']*)'")
RECORD = re.compile(r"\[p2f\] (TRUTH|BLOCK) (BEGIN|END)\s*$")
ROW = re.compile(r"^(?:- )?([A-Za-z]\w*_\d+):[ \t]+(\S.*)$")
RESULT = re.compile(r"^(?:(?:<[^>\n]*>|\[/?INST\]|Assigned!)[ \t]*)*Result:\s*(.*)$")
SUFFIX = ", TRUE location (oracle)"


def _rows(lines, kind, bad):
    rows = {}
    for line in lines:
        if m := ROW.match(line):
            obj, loc = m.groups()
            if obj in rows and rows[obj] != loc:
                bad.append(f"{kind}: conflicting rows for {obj}: {rows[obj]!r} and {loc!r}")
            rows[obj] = loc
    return rows


def _records(lines, bad):
    """Yield complete records with their log line ranges."""
    record = None
    for i, line in enumerate(lines):
        if not (m := RECORD.search(line)):
            continue
        kind, edge = m.groups()
        if edge == "BEGIN":
            if record:
                bad.append(f"{record[0]} without END at line {record[1] + 1}")
            record = kind, i
        elif record and record[0] == kind:
            yield kind, record[1], i, _rows(lines[record[1] + 1:i], kind, bad)
            record = None
        else:
            bad.append(f"{kind} END without BEGIN at line {i + 1}")
    if record:
        bad.append(f"{record[0]} without END at line {record[1] + 1}")


def exact_truth(text: str, all_rows: bool):
    """Compare each block to the immediately preceding logged true graph."""
    n, bad, truth = 0, [], None
    for kind, start, end, rows in _records(text.splitlines(), bad):
        if truth and (kind != "BLOCK" or truth[0] != start - 1):
            bad.append(f"TRUTH at line {truth[0] + 1} without paired BLOCK")
            truth = None
        if kind == "TRUTH":
            truth = end, rows
            continue
        if truth is None:
            bad.append(f"BLOCK at line {start + 1} without paired TRUTH")
            continue
        true_rows = truth[1]
        truth = None
        for obj, loc in rows.items():
            n += 1
            if obj not in true_rows:
                bad.append(f"{obj}: in block ({loc}) but missing from the true graph")
            elif loc not in (true_rows[obj], true_rows[obj] + SUFFIX):
                bad.append(f"{obj}: block says {loc!r}, true graph says {true_rows[obj]!r}")
        if all_rows:
            bad.extend(f"{obj}: in true graph ({loc}) but missing from the block"
                       for obj, loc in true_rows.items() if obj not in rows)
    if truth:
        bad.append(f"TRUTH at line {truth[0] + 1} without paired BLOCK")
    return n, bad


def _location(row):
    return row.removesuffix(SUFFIX).partition(" in ")[0]


def check_moves(lines: list[str]):
    """Check successful moves against the next block that describes the object."""
    checked, bad, unchecked = 0, [], []
    records = {start: (kind, end, rows) for kind, start, end, rows in _records(lines, [])}
    pending = {}
    action = None
    need_observation = set()
    in_observation = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if i in records:
            kind, end, rows = records[i]
            if action:
                unchecked.append(f"agent {action[0]} {action[1]} {action[2]}: no result before the next oracle record")
                action = None
            need_observation.clear()
            in_observation = False
            if kind == "BLOCK":
                for obj in pending.keys() & rows.keys():
                    uid, verb, allowed = pending.pop(obj)
                    checked += 1
                    loc = _location(rows[obj])
                    if not (loc in allowed if verb == "Place" else loc.startswith("held by ")):
                        want = sorted(allowed) if verb == "Place" else "held"
                        bad.append(f"after agent {uid} {verb} {obj}, expected {want}: block says {rows[obj]!r}")
            i = end + 1
            continue

        if "Now Executing:" in line:
            if action:
                unchecked.append(f"agent {action[0]} {action[1]} {action[2]}: no result before the next action")
            action, in_observation = None, False
            if m := ACT.search(line):
                args = [arg.strip() for arg in m[3].split(",")]
                if m[2] == "Pick" or len(args) >= 3:
                    action = m[1], m[2], args[0], args[2] if m[2] == "Place" else None
        elif m := RESULT.match(line):
            in_observation = True
            if action and m[1].startswith("Successful execution"):
                uid, verb, obj, target = action
                if obj in pending:
                    unchecked.append(f"{obj}: another successful move before an oracle block showed the object")
                allowed = {target} if target is not None else set()
                pending[obj] = uid, verb, allowed
                if verb == "Place":
                    need_observation.add(obj)
                else:
                    need_observation.discard(obj)
            action = None
        elif in_observation:
            row = ROW.match(line.removeprefix("Objects: "))
            if row and row[1] in need_observation:
                pending[row[1]][2].add(_location(row[2]))
                need_observation.remove(row[1])
            elif line.startswith(("[p2f]", "Sim Step", "Current step", "Metrics", "Thought:")):
                in_observation = False
        i += 1

    if action:
        unchecked.append(f"agent {action[0]} {action[1]} {action[2]}: no result before episode end")
    for obj, (uid, verb, _) in pending.items():
        unchecked.append(f"agent {uid} {verb} {obj}: no subsequent oracle block row in this episode")
    return checked, bad, unchecked


def arm_flags(name: str) -> set:
    """Trailing suffixes of an arm name, as the runner reads them: 'state3_o_m_n' -> {'_o', '_m', '_n'}."""
    fl = set()
    while name[-2:] in ("_t", "_o", "_m", "_n"):
        fl.add(name[-2:])
        name = name[:-2]
    return fl


def masked_ok(text: str) -> tuple:
    """Masked arms (_m): every block row's location is only 'withheld' words, and each block has its TRUTH log."""
    n, bad = 0, []
    for m in re.finditer(r"\[p2f\] BLOCK BEGIN\n(.*?)\n\[p2f\] BLOCK END", text, re.S):
        for line in m[1].splitlines()[1:]:
            if line.startswith("- "):
                n += 1
                loc = line.split(":", 1)[1].split() if ":" in line else []
                if not loc or any(w != "withheld" for w in loc):
                    bad.append(f"masked row shows a location: {line!r}")
    if text.count("[p2f] TRUTH BEGIN") != text.count("[p2f] BLOCK BEGIN"):
        bad.append("masked arm: TRUTH logs and blocks are not paired")
    return n, bad


def main() -> None:
    root, bad, logs = Path(sys.argv[1]), 0, 0
    for arm in sorted(p for p in root.iterdir() if p.is_dir()):
        checked = rows = mismatches = 0
        for log in sorted(arm.glob("*/run.log")):
            logs += 1
            text = ANSI.sub("", log.read_text(errors="replace"))
            fl = arm_flags(arm.name)
            if "_m" in fl and "_o" in fl:  # Stage 4 masked control: rows must hide every location
                n, errs = masked_ok(text)
                rows += n
                for e in errs:
                    print(f"  {log}: MASK {e}")
                mismatches += len(errs)
                continue
            if "_o" not in fl:
                leak = len(re.findall(r"\[p2f\] TRUTH BEGIN", text))
                leak += len(re.findall(r"\[p2f\] BLOCK BEGIN\n(?:(?!\[p2f\] BLOCK END).)*?"
                                       r"(?:true location|true[- ]state)", text, re.S | re.I))
                if leak:
                    print(f"  {log}: {leak} ordinary-arm records with true-state text")
                mismatches += leak
                continue
            eps = episodes(text)
            if not eps:
                print(f"  {log}: UNCHECKED moves, no episode boundaries")
                eps = [{"episode": "unknown", "lines": text.splitlines()}]
            for ep in eps:
                lines = ep["lines"]
                n, errors = exact_truth("\n".join(lines), all_rows=arm.name.startswith("state"))
                rows += n
                if not any("[p2f] BLOCK BEGIN" in line for line in lines):
                    print(f"  {log} ep {ep['episode']}: UNCHECKED oracle rows, no logged blocks")
                if ep["episode"] != "unknown":
                    moves, move_errors, unchecked = check_moves(lines)
                    checked += moves
                    errors.extend(move_errors)
                    for info in unchecked:
                        print(f"  {log} ep {ep['episode']}: UNCHECKED {info}")
                for error in errors:
                    print(f"  {log} ep {ep['episode']}: MISMATCH {error}")
                mismatches += len(errors)
        bad += mismatches
        print(f"{arm.name}: {rows} oracle rows and {checked} simulator moves checked, {mismatches} mismatches")
    print("UNCHECKED: independent simulator state and holder identity where the log lacks them; "
          "oracle talk blocks are not dumped by the frozen logger.")
    if not logs:
        print("No run.log files found")
    print("ORACLE", "OK" if logs and not bad else "FAILED")
    sys.exit(bool(bad or not logs))


if __name__ == "__main__":
    main()
