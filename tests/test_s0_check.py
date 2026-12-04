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
