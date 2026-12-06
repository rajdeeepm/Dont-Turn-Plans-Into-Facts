"""The Stage 0 delivery checker must catch wrong bodies, wrong steps, wrong senders and duplicates (review 03)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/stage2"))
from s0_check import count_msg, entries, talks  # noqa: E402

SENDER = 'Thought: I need to talk.\nTalk["I will check the bedroom. You check the kitchen."\n]\n' \
         'Assigned!Result: Success, your message has been delivered!\nObjects: No objects found yet\n\nCurrent step is 2\n\n' \
         'Thought: I need to talk.\nTalk[I will move the cup.]\nAssigned!Result: \nObjects: x\nThe last response can not be parsed.\n' \
         'Current step is 4\n'
GOOD = 'New dialogue\nStep 3, task giver:"""I will check the bedroom. You check the kitchen."\n""\n\nCurrent step is 3\n'


def test_talks_keeps_only_delivered_messages():
    assert talks(SENDER) == [(2, "I will check the bedroom. You check the kitchen.")]


def test_exact_match_counts_once_and_rejects_corruptions():
    (s, t), = talks(SENDER)
    assert count_msg(entries(GOOD), s + 1, "task giver", t) == 1
    assert count_msg(entries(GOOD.replace("kitchen", "garage")), s + 1, "task giver", t) == 0  # wrong body
    assert count_msg(entries(GOOD.replace("Step 3", "Step 5")), s + 1, "task giver", t) == 0  # wrong step
    assert count_msg(entries(GOOD.replace("task giver", "task receiver")), s + 1, "task giver", t) == 0  # wrong sender
    assert count_msg(entries(GOOD + GOOD), s + 1, "task giver", t) == 2  # duplicate is visible


def test_empty_message_counts_as_sent():
    """An answer dropped to empty (unclosed reasoning) is still a delivered Talk[]; it must be counted, not ignored."""
    from s0_check import talks
    trace = ("Talk[]\nAssigned!Result: Success, your message has been delivered!\nCurrent step is 6\n"
             "Talk[I am listening.]\nAssigned!Result: Success, your message has been delivered!\nCurrent step is 8\n")
    assert talks(trace) == [(6, "")]


def test_message_with_blank_line_matches_its_prefix():
    """Dialogue lines are split at blank lines; a message with a blank line inside is received up to it."""
    from s0_check import entries, norm, same
    sent = "ESTIMATE: the task needs three objects and none are found yet, so search.\n\nUPDATE: start in bedroom 1."
    recv = entries('Step 6, task giver:""' + sent + '\n')
    assert len(recv) == 1 and same(recv[0][2], sent)
    assert not same(norm("ESTIMATE: short"), sent)  # too short to accept as a prefix
    assert not same(norm("UPDATE: start in bedroom 1 and keep searching every room"), sent)


def _exact_case(extra_read=False, trace_text=None, ingest=True):
    from s0_check import Prompt, exact
    msg = '"I will check the bedroom.\n\nThen the kitchen."'
    lines = [f"[p2f] speech sent from=agent_1 sha=abc123 text={msg!r}",
             "[p2f] speech read uid=0 from=agent_1 sha=abc123 step=2",
             "[p2f] delivered step=2 uid=0 lines=1"]
    if ingest:
        lines.append(f"[p2f] ingest step=2 src=task giver text={msg[:60]!r}")
    if extra_read:  # the same batch read again later (the s2 stale-speech bug)
        lines += ["[p2f] speech read uid=0 from=task giver sha=abc123 step=3", "[p2f] delivered step=3 uid=0 lines=1"]
    line = f'Step 2, task giver:""{msg}""'
    tr = {"0": trace_text if trace_text is not None else "New dialogue\n" + line + "\n", "1": ""}

    return exact(lines, tr, {"0": [Prompt(2, 2, "talk prompt", tr["0"])], "1": []}, "full", "t")


def test_exact_ok_and_failures():
    assert _exact_case() == []
    assert any("no matching send" in f for f in _exact_case(extra_read=True))
    altered = 'New dialogue\nStep 2, task giver:""' + '"I will check the bedroom.\n\nThen the garage."' + '""\n'
    assert any("action trace x0" in f for f in _exact_case(trace_text=altered))
    assert any("tracker ingested" in f for f in _exact_case(ingest=False))


def test_oracle_exact_truth():
    from s0_oracle_check import exact_truth
    t = ("[p2f] TRUTH BEGIN\nvase_0:  floor_living_room_1 in living_room_1\ncup_1: table_3 in kitchen_1\n[p2f] TRUTH END\n"
         "[p2f] BLOCK BEGIN\nWhere\n- vase_0: floor_living_room_1 in living_room_1\n- cup_1: table_3 in kitchen_1\n[p2f] BLOCK END")
    assert exact_truth(t, True) == (2, [])
    assert exact_truth(t.replace("- cup_1: table_3 in kitchen_1", "- cup_1: table_3 in kitchen_1, TRUE location (oracle)"), True) == (2, [])
    assert exact_truth(t.replace("- cup_1: table_3", "- cup_1: table_39"), True)[1]   # wrong place (prefix trap)
    assert exact_truth(t.replace("- vase_0: floor", "- vase_0: held by you floor"), True)[1]  # wrong holder
    assert exact_truth(t.replace("- cup_1: table_3 in kitchen_1\n", ""), True)[1]     # missing row in state_o
    assert exact_truth(t.replace("- cup_1: table_3 in kitchen_1\n", ""), False)[1] == []  # full_t_o lists only some


def _send(body):
    return f"[p2f] speech sent from=agent_1 sha=abc text={body!r}"


def _read(step):
    return f"[p2f] speech read uid=0 from=agent_1 sha=abc step={step}"


def _row(step, body):
    return f'Step {step}, task giver:""{body}""\n'


def _check(lines, trace="", prompts=(), base="raw"):
    from s0_check import exact
    return exact(lines, {"0": trace, "1": ""}, {"0": prompts, "1": []}, base, "test")


def test_identical_sends_must_match_separate_batches():
    body = "Same message"
    lines = [_send(body), "Sim Step 1", _read(2), _read(2),
             _send(body), "Sim Step 2", "[DEBUG] Now Executing: {0: ('Wait', None, None)}"]
    failures = _check(lines, _row(2, body) * 2)
    assert any("never read" in f for f in failures)
    assert any("duplicate or stale" in f for f in failures)
    lines.pop(3)
    lines.insert(5, _read(3))
    assert _check(lines, _row(2, body) + _row(3, body)) == []


def test_missing_read_when_receiver_later_plans_without_delivered():
    lines = [_send("missed"), "Sim Step 1", "[DEBUG] Now Executing: {1: ('Wait', None, None)}",
             "Sim Step 2", "[DEBUG] Now Executing: {0: ('Navigate', 'kitchen', None)}"]
    assert any("never read" in f for f in _check(lines))


def test_stopped_missing_read_and_prompt_leak(capsys):
    from s0_check import Prompt
    body = "message after stop"
    lines = ["[p2f] stop uid=0 step=1 done=True cap=False", _send(body), "Sim Step 1"]
    assert _check(lines) == []
    assert "1 missing reads" in capsys.readouterr().out
    lines += [_read(2)]
    assert _check(lines) == []
    assert "1 reads by stopped robots" in capsys.readouterr().out
    assert any("post-stop speech" in f for f in _check(lines, prompts=[Prompt(3, 1, "later", _row(2, body))]))
    assert any("unexpected dialogue" in f for f in _check(lines, prompts=[Prompt(3, 2, "later", _row(3, body))]))


def test_each_saved_prompt_and_whole_dialogue_lines():
    from s0_check import Prompt
    body = '"Line one\n\nLine two"'
    row = _row(2, body)
    lines = [_send(body), "Sim Step 1", _read(2)]
    prompts = [Prompt(2, 2, "first talk", row), Prompt(4, 4, "second talk", row),
               Prompt(8, 8, "action prompt", row), Prompt(9, 6, "copied talk prompt", row)]
    assert _check(lines, row, prompts) == []
    assert any("first talk x0" in f for f in _check(lines, row, [Prompt(2, 2, "first talk", ""), *prompts[1:]]))
    assert any("second talk x2" in f for f in _check(lines, row, [Prompt(4, 4, "second talk", row * 2)]))
    assert any("action prompt x0" in f for f in _check(lines, row, [Prompt(8, 8, "action prompt", row.rstrip() + " EXTRA\n")]))
    assert any("unexpected dialogue line at step 5" in f for f in _check(lines, row, [Prompt(8, 8, "action", row + _row(5, body))]))


def test_tracker_checks_full_text_when_available_and_reports_prefix(capsys):
    body = "x" * 60 + "tail"
    lines = [_send(body), "Sim Step 1", _read(2)]
    assert _check(lines + [f"[p2f] ingest step=2 src=task giver text={body!r}"], _row(2, body), base="full") == []
    assert "only 60" not in capsys.readouterr().out
    wrong = body + " wrong"
    assert any("tracker ingested" in f for f in
               _check(lines + [f"[p2f] ingest step=2 src=task giver text={wrong!r}"], _row(2, body), base="full"))
    assert _check(lines + [f"[p2f] ingest step=2 src=task giver text={body[:60]!r}"], _row(2, body), base="full") == []
    assert "only 60 chars are compared" in capsys.readouterr().out


def test_saved_prompts_include_numbered_copies_and_final(tmp_path):
    from s0_check import saved_prompts
    root = tmp_path / "prompts/0"
    episode = root / "episode_7_0"
    episode.mkdir(parents=True)
    (episode / "4-prompts_message-0.txt").write_text("first")
    (episode / "12-prompts_message-0.txt").write_text("copy")
    (episode / "12-prompts-0.txt").write_text("action")
    (root / "prompts_message-episode_7_0-0.txt").write_text("final")
    assert [(p.saved, p.built, p.text) for p in saved_prompts(tmp_path, "0", "7")] == [
        (12, 12, "action"), (4, 4, "first"), (12, 6, "copy"), (12, 6, "final")]


def _oracle(truth, block):
    return f"[p2f] TRUTH BEGIN\n{truth}\n[p2f] TRUTH END\n[p2f] BLOCK BEGIN\n{block}\n[p2f] BLOCK END"


def test_oracle_orphans_conflicts_and_suffix():
    from s0_oracle_check import exact_truth
    truth = "cup_1: table_3 in kitchen"
    block = "- " + truth
    assert exact_truth(_oracle(truth, block + ", TRUE location (oracle)"), True) == (1, [])
    for suffix in (", made up", ", TRUE location (oracle) extra", ",  TRUE location (oracle)"):
        assert exact_truth(_oracle(truth, block + suffix), True)[1]
    for t, b in ((truth + "\ncup_1: floor_kitchen_1", block),
                 (truth, "- cup_1: floor_kitchen_1\n" + block)):
        assert any("conflicting rows" in e for e in exact_truth(_oracle(t, b), True)[1])
    assert any("without paired TRUTH" in e for e in
               exact_truth("[p2f] BLOCK BEGIN\n" + block + "\n[p2f] BLOCK END", True)[1])
    assert any("without paired BLOCK" in e for e in
               exact_truth(_oracle(truth, block).split("\n[p2f] BLOCK BEGIN")[0], True)[1])


def test_oracle_place_requires_exact_target_or_next_simulator_location():
    from s0_oracle_check import check_moves
    place = ["[DEBUG] Now Executing: {0: ('Place', 'cup_1, on, table_3', None)}",
             "Result: Successful execution!", "Objects: plate_1: shelf_2", "cup_1: floor_kitchen_1 in kitchen"]
    def check(location):
        row = f"cup_1: {location}"
        return check_moves(place + _oracle(row, "- " + row).splitlines())

    assert check("table_3 in kitchen") == (1, [], [])
    assert check("floor_kitchen_1 in kitchen") == (1, [], [])
    for location in ("table_39", "floor_living_room_1", "held by you"):
        assert check(location)[1]


def test_oracle_actions_do_not_cross_episode_boundaries(tmp_path, monkeypatch, capsys):
    from s0_oracle_check import main
    import pytest

    log = tmp_path / "state_o" / "0000-0002" / "run.log"
    log.parent.mkdir(parents=True)
    log.write_text("Episode 10\n[DEBUG] Now Executing: {0: ('Place', 'cup_1, on, table_3', None)}\n"
                   "Result: Successful execution!\nEpisode 11\n"
                   + _oracle("cup_1: shelf_1", "- cup_1: shelf_1"))
    monkeypatch.setattr(sys, "argv", ["s0_oracle_check.py", str(tmp_path)])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "0 simulator moves checked" in out
    assert "ep 10: UNCHECKED" in out


def test_duplicate_read_cannot_use_an_identical_later_send_without_sim_markers():
    body = "same"
    lines = [_send(body), _read(2), "[p2f] delivered step=2 uid=0 lines=1",
             _send(body), _read(2), "[DEBUG] Now Executing: {0: ('Wait', None, None)}"]
    assert any("speech read after delivery" in f for f in _check(lines, _row(2, body) * 2))


def test_delivery_cli_checks_every_saved_prompt(tmp_path, monkeypatch, capsys):
    from s0_check import main
    import pytest

    chunk = tmp_path / "raw" / "0000-0001"
    res = chunk / "results" / "p2f_dev.json.gz"
    prompts = res / "prompts/0/episode_7_0"
    prompts.mkdir(parents=True)
    body = "I can check the room."
    for uid in ("0", "1"):
        trace = res / "traces" / uid / f"trace-episode_7_0-{uid}.txt"
        trace.parent.mkdir(parents=True)
        trace.write_text(_row(2, body) if uid == "0" else "")
    (prompts / "2-prompts_message-0.txt").write_text("")
    (prompts / "4-prompts_message-0.txt").write_text(_row(2, body))
    (chunk / "run.log").write_text("\n".join(["Episode 7", _send(body), "Sim Step 1", _read(2),
                                                "task_state_success: 0.0"]))
    monkeypatch.setattr(sys, "argv", ["s0_check.py", str(tmp_path), "raw", "7"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
    assert "2-prompts_message-0.txt x0" in capsys.readouterr().out
