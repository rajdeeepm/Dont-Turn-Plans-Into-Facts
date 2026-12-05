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
    from s0_check import exact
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

    class P:  # a saved talk prompt
        def read_text(self, errors=None):
            return tr["0"]
    return exact(lines, tr, {"0": P(), "1": None}, "full", "t")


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
