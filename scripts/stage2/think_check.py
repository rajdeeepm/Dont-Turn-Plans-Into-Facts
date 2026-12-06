"""Audit the frozen thinking logs: think_check.py <results dir>."""
import argparse
import ast
from collections import Counter, defaultdict
from pathlib import Path
import re

from episode_log import ANSI

ANSWER = re.compile(r"\[p2f\] thinking chars=\d+ answer=(.*)$")
CUTOFF = re.compile(r"\[p2f\] llm cut off at max_tokens: (.*)$")
DROP = re.compile(r"\[p2f\] thinking .*?answer dropped \(\d+ chars\)(?: reason=(.*))?$")
SPEECH = re.compile(r"\[p2f\] speech sent from=agent_[01] sha=\w+ text=(.*)$")
EXECUTED = re.compile(r"(?:Now Executing|High-level actions): (\{.*\})$")
STOP = re.compile(r"\[p2f\] stop uid=([01]) step=(\d+)")
ERROR_TOOL = re.compile(r'Result: Tool "(.*)" not found')
WRAPPER = re.compile(r"<\|(?:im_start|im_end|eot_id|start_header_id|end_header_id)\|>"
                     r"|</?s>|<start_of_turn>|<end_of_turn>|\[/?INST\]")
REASONING = re.compile(
    r"</?think>|<\|channel>|<channel\|>|^\s*thought[^\S\r\n]*\r?$"
    r"|\bthinking process\b|^\s*(?:\*\*)?(?:analysis|reasoning)\s*:"
    r"|^\s*(?:\d+[.)]\s*)?(?:\*\*)?(?:analy[sz]e|understand|parse) (?:the|this) (?:task|request|instruction)"
    r"|^\s*let me (?:think|reason|analy[sz]e)\b",
    re.I | re.M,
)
THOUGHT = re.compile(r"^\s*Thought\s*:", re.I | re.M)
BOUNDARY = re.compile(r"^\s*(?:\[p2f\]|\[DEBUG\]|\[EVAL RUNNER|Sim Step |Episode \d+"
                      r"|Result:|Objects:|Current step is |Instruction:|Metrics |={5,})"
                      r"|^[A-Za-z]\w*_\d+:\s")


def _literal(text):
    try:
        return ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return text


def _leak(body: str, allow_thought: bool):
    m = REASONING.search(body)
    if m:
        return m.start()
    if m := THOUGHT.search(body):
        if not allow_thought or body[:m.start()].strip():
            return 0
    return None


def audit(text: str):
    """Return counts and examples from one run.log."""
    lines = ANSI.sub("", text).split("\n")
    calls, cutoffs, drops, leaks, unpaired = Counter(), Counter(), Counter(), Counter(), Counter()
    examples = []
    # The client prints cut-off, drop and answer records consecutively for one call.
    cutoff, drop, answer = None, None, None
    kind = None
    rollout = []

    def scan(source, i, body, allow_thought=False):
        if not isinstance(body, str):
            return
        start = _leak(body, allow_thought)
        if start is not None:
            leaks[source] += 1
            examples.append((i, f"LEAK {source}: {body[max(0, start - 40):start + 180]!r}"))

    def finish(inferred=None):
        nonlocal kind, cutoff, drop, answer
        call_type = kind or inferred or "unknown"
        if answer:
            calls[call_type] += 1
            scan(f"{call_type} answer preview", *answer, allow_thought=call_type != "talk")
        if cutoff:
            (cutoffs if answer else unpaired)[call_type] += 1
            examples.append((cutoff[0], f"CUT-OFF {call_type}: {cutoff[1]!r}"))
        if drop:
            drops[(call_type, drop[1])] += 1
            examples.append((drop[0], f"DROP {call_type}: {drop[1]}"))
        kind = cutoff = drop = answer = None

    for i, line in enumerate(lines, 1):
        # Action generation prints two separators with an empty message in between.
        if line.strip() == "===========" and [s.strip() for s in lines[i:i + 2]] == ["", "==========="]:
            finish()
            kind = "action"
        elif m := re.search(r"\[p2f\] (talk|full) block step=", line):
            finish()
            kind = "talk" if m[1] == "talk" else "action"
        elif m := SPEECH.search(line):
            scan("sent speech", i, _literal(m[1]))
        elif m := CUTOFF.search(line):
            if answer or cutoff:
                finish()
            cutoff = i, _literal(m[1])
        elif m := DROP.search(line):
            if answer or drop:
                finish()
            drop = i, m[1] or "unspecified"
        elif m := ANSWER.search(line):
            if answer:
                finish()
            answer = i, _literal(m[1])
        elif m := EXECUTED.search(line):
            actions = _literal(m[1])
            if isinstance(actions, dict):
                inferred = "action"
                for action in actions.values():
                    if isinstance(action, tuple) and len(action) >= 2:
                        if action[0] == "Talk":
                            inferred = "talk"
                        scan("executed tool", i, action[0])
                        scan("executed message" if action[0] == "Talk" else "executed arguments", i, action[1])
                if "Now Executing:" in line:
                    finish(inferred)
            else:
                scan("executed action", i, m[1])
        elif "[p2f] talk turn skipped" in line:
            finish("talk")
        elif m := STOP.search(line):
            finish("talk" if int(m[1]) + int(m[2]) in (2, 4, 6) else "action")
        elif re.match(r"^\s*(?:Episode \d+|Sim Step |Metrics For Run |Skipping evaluating episode:)", line):
            finish()

        if m := ERROR_TOOL.search(line):
            scan("rejected tool", i, m[1])
        # Rollout prints the full formatted answer before the Assigned! stopword.
        # Exclude prompts, world rows, and debug records from that answer.
        visible = WRAPPER.sub("", line).strip("\r")
        if "Assigned!" in visible and not BOUNDARY.match(visible):
            prefix = visible.split("Assigned!", 1)[0]
            payload = rollout + ([(i, prefix)] if prefix else [])
            if payload:
                scan("rollout answer", payload[0][0], "\n".join(s for _, s in payload), allow_thought=True)
            rollout = []
        elif BOUNDARY.match(visible):
            rollout = []
        elif visible.strip() or rollout:
            rollout.append((i, visible))

    finish()
    return calls, cutoffs, drops, leaks, unpaired, sorted(examples)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    root = parser.parse_args().results
    groups = defaultdict(list)
    for log in sorted(root.glob("*/*/*/run.log")):
        model, arm, _, _ = log.relative_to(root).parts
        groups[model, arm].append(log)
    if not groups:
        print(f"No <model>/<arm>/<chunk>/run.log files in {root}")
        return 1

    failed = False
    for (model, arm), logs in groups.items():
        calls, cutoffs, drops, leaks, unpaired = Counter(), Counter(), Counter(), Counter(), Counter()
        examples = []
        for log in logs:
            with log.open(errors="replace", newline="") as f:
                c, k, d, l, u, e = audit(f.read())
            calls.update(c)
            cutoffs.update(k)
            drops.update(d)
            leaks.update(l)
            unpaired.update(u)
            examples.extend((log.relative_to(root), i, body) for i, body in e)
        total, cuts = calls.total(), cutoffs.total()
        rate = f"{cuts}/{total} ({cuts / total:.1%})" if total else f"{cuts}/0"
        if leaks or (total and cuts * 20 >= total):
            gate = "FAIL"
            failed = True
        elif not total or unpaired:
            gate = "UNCHECKED"
        else:
            gate = "PASS"
        print(f"{model} {arm}: thinking calls={total}, answer cut-offs={rate}, "
              f"drops={drops.total()}, leak hits={leaks.total()}, <5% cutoff / zero leaks gate {gate}")
        for kind in ("action", "talk", "unknown"):
            n, k = calls[kind], cutoffs[kind]
            rate = f"{k / n:.1%}" if n else "n/a"
            reasons = ", ".join(f"{r}={v}" for (t, r), v in sorted(drops.items()) if t == kind) or "0"
            extra = f", unpaired cut-offs={unpaired[kind]}" if unpaired[kind] else ""
            print(f"  {kind}: thinking calls={n}, cut-offs={k} ({rate}){extra}, drops: {reasons}")
        if unpaired:
            print(f"  UNCHECKED: {unpaired.total()} cut-offs without a thinking answer record "
                  "(OFF calls or incomplete logs)")
        if not total:
            print("  UNCHECKED: no thinking-call records for the rate denominator")
        if calls["unknown"] or any(t == "unknown" for t, _ in drops):
            print("  UNCHECKED: call type where planner context is missing")
        for log, i, body in examples:
            print(f"  {log}:{i}: {body}")
    print("UNCHECKED: unlogged answer text (thinking previews stop at 80 chars), "
          "reasoning with no detectable signature, and simulator action legality or stopping.")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
