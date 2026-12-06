import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/stage2"))
from think_check import audit, main  # noqa: E402


def _answer(text):
    return f"[p2f] thinking chars=42 answer={text!r}"


def test_thinking_calls_and_drops_by_type():
    lines = [
        "===========", "", "===========",
        "[p2f] llm cut off at max_tokens: 'thinking tail'",
        "[p2f] thinking unclosed, answer dropped (210 chars) reason=cut off",
        _answer(""),
        "[DEBUG] Now Executing: {0: ('Wait', None, None)}",
        "[p2f] thinking unclosed, answer dropped (15 chars) reason=bare thought label",
        _answer(""),
        "[p2f] talk turn skipped (empty answer) step=4 uid=0",
        _answer("I can take the cup."),
        "[DEBUG] Now Executing: {0: ('Talk', 'agent_0<|SEP|>I can take the cup.', None)}",
        "[DEBUG] Now Executing: {1: ('Talk', 'I am listening.', None)}",
        _answer("Thought: I am done.\nDone[]"),
        "[p2f] stop uid=1 step=100 done=True cap=False",
    ]
    calls, cuts, drops, leaks, _, examples = audit("\n".join(lines))
    assert calls == {"action": 2, "talk": 2}
    assert cuts == {"action": 1}
    assert drops == {("action", "cut off"): 1, ("talk", "bare thought label"): 1}
    assert not leaks
    assert len(examples) == 3


def test_scan_preview_full_rollout_parsed_arguments_and_messages():
    lines = [
        "===========", "", "===========",
        _answer("thought\r\nWe need to find the cup."),
        "[DEBUG] Now Executing: {0: ('Navigate', 'kitchen', None)}",
        "We need to reason about where it is.\nThought: I will look.\nNavigate[kitchen]\nAssigned!",
        "Result: Something happened.",
        "Thought: I know the cup is there.\nPick[cup_1]\nAssigned!",
        "[DEBUG] Now Executing: {1: ('Pick', 'cup_1 <think>leak', None)}",
        "[p2f] speech sent from=agent_0 sha=abc text='Hello.\\nThinking Process:\\nlet me check'",
        "[DEBUG] Now Executing: {1: ('Talk', 'agent_1<|SEP|>Hi. <|channel>thought', None)}",
        "[p2f] llm cut off at max_tokens: '<think>raw discarded text'",
        "[p2f] thinking unclosed, answer dropped (210 chars) reason=cut off",
        _answer(""),
        "[p2f] talk turn skipped (empty answer) step=4 uid=0",
    ]
    _, _, _, leaks, _, examples = audit("\n".join(lines))
    assert leaks == {"action answer preview": 1, "rollout answer": 1, "executed arguments": 1,
                     "sent speech": 1, "executed message": 1}
    assert any("We need to reason" in e for _, e in examples)
    assert any("thought\\r\\n" in e for _, e in examples)


def test_arm_gate_is_strictly_under_five_percent(tmp_path, monkeypatch, capsys):
    clean = [_answer("Thought: Look.\nWait[]"), "[DEBUG] Now Executing: {0: ('Wait', None, None)}"]
    cut = ["[p2f] llm cut off at max_tokens: 'cut'", _answer(""), clean[1]]
    for arm, n in (("raw", 19), ("evu_t", 20)):
        chunk = tmp_path / "gemma" / arm / "0000-0001"
        chunk.mkdir(parents=True)
        (chunk / "run.log").write_text("\n".join(clean * n + cut))
    monkeypatch.setattr(sys, "argv", ["think_check.py", str(tmp_path)])
    assert main() == 1
    out = capsys.readouterr().out
    assert "gemma raw: thinking calls=20, answer cut-offs=1/20 (5.0%)" in out
    assert "gemma evu_t: thinking calls=21, answer cut-offs=1/21 (4.8%)" in out
    assert "gemma/evu_t/0000-0001/run.log:41: CUT-OFF action" in out
    assert "gate FAIL" in out and "gate PASS" in out


def test_off_cutoff_is_classified_without_creating_thinking_call():
    log = "\n".join(["===========", "", "===========", "[p2f] llm cut off at max_tokens: 'tail'",
                    "[DEBUG] Now Executing: {0: ('Wait', None, None)}"])
    calls, cuts, drops, leaks, unpaired, _ = audit(log)
    assert not (calls or cuts or drops or leaks)
    assert unpaired == {"action": 1}
