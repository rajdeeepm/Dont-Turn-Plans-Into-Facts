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
