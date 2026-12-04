"""Regression tests for the six FullBelief bugs reported in the Dec 3 research roadmap (section 2.1).

Each test is written so that it FAILED on the Dec 3 code (FullBelief VERSION full-2) and passes after the fix.
"""
from p2f.partnr.full_belief import FullBelief


def a(act, obj, loc="none", kind="move"):
    return {"act_type": act, "kind": kind, "object": obj, "location": loc}


def tracker(acts, text="x", step=2):
    t = FullBelief(mode="full")
    t.parse = lambda s, x: acts
    t.ingest([{"step": step, "source": "task giver", "content": text}])
    return t


def say(t, acts, text, step):
    t.parse = lambda s, x: acts
    t.ingest([{"step": step, "source": "task giver", "content": text}])


def done_line(s):
    return next((l for l in s.splitlines() if l.startswith("Already done")), "")


def test_bug1_quantity_both_needs_two_objects_at_target():
    t = tracker([a("intention", "both cushions", "bedroom")])
    s = t.summary("cushion_0: bed_1 in bedroom_1\ncushion_1: couch_2 in living_room_1")
    assert "cushion" not in done_line(s)
    assert "both cushions -> bedroom" in s
    s = t.summary("cushion_0: bed_1 in bedroom_1\ncushion_1: chair_3 in bedroom_1")
    assert "both cushions -> bedroom" in done_line(s)


def test_bug1_plural_without_number_needs_every_seen_match():
    t = tracker([a("intention", "the cushions", "bedroom")])
    assert "cushion" not in done_line(t.summary("cushion_0: bed_1 in bedroom_1\ncushion_1: couch_2 in living_room_1"))


def test_bug2_instance_id_is_kept():
    t = tracker([a("intention", "cushion_2", "cabinet")])
    s = t.summary("cushion_1: cabinet_3 in kitchen_1\ncushion_2: chair_4 in living_room_1")
    assert "cushion" not in done_line(s)
    assert "cushion_2: chair_4 in living_room_1, OBSERVED" in s and "cushion_1:" not in s
    assert "cushion_2 -> cabinet" in done_line(t.summary("cushion_2: cabinet_3 in kitchen_1"))


def test_bug3_search_with_a_place_needs_the_object_there():
    t = tracker([a("request", "bees", "kitchen", "search")])
    assert "bees" not in done_line(t.summary("toy_bee_1: table_10 in living_room_1"))
    assert "look for bees in kitchen" in done_line(t.summary("toy_bee_1: counter_3 in kitchen_1"))


def test_bug3_search_without_a_place_is_done_when_found_anywhere():
    t = tracker([a("request", "bees", "none", "search")])
    assert "look for bees" in done_line(t.summary("toy_bee_1: table_10 in living_room_1"))


def test_bug4_unknown_is_not_labelled_observed():
    t = tracker([a("intention", "cup", "table")])
    s = t.summary("cup_1: unknown")
    assert "OBSERVED" not in [l for l in s.splitlines() if "cup_1" in l][0]


def test_bug5_a_guess_does_not_cancel_a_plan():
    t = tracker([a("intention", "cup", "table")], "I'll move the cup to the table.")
    say(t, [a("inference", "cup", "counter")], "I might have seen the cup on the counter.", 4)
    assert [c.status for c in t.ledger if c.act == "intention"] == ["active"]
    s = t.summary("cup_1: unknown")
    assert "cup -> table" in s and "counter" in s


def test_bug5_a_correction_or_new_plan_still_replaces():
    t = tracker([a("intention", "cup", "table")], "I'll move the cup to the table.")
    say(t, [a("correction", "cup", "shelf")], "Sorry, I meant the shelf.", 4)
    s = t.summary("cup_1: unknown")
    assert "cup -> shelf" in s and "cup -> table" not in s
    t = tracker([a("intention", "cup", "table")], "I'll move the cup to the table.")
    say(t, [a("request", "cup", "table")], "Actually, could you move the cup?", 4)
    s = t.summary("cup_1: unknown")
    assert "Requests to you, not seen done: cup -> table" in s and "plans, not facts): none" in s


def test_bug6_completion_seen_once_stays_done_and_location_is_separate():
    t = tracker([a("intention", "cup", "table")])
    assert "cup -> table" in done_line(t.summary("cup_1: table_5 in dining_room_1"))
    s = t.summary("cup_1: held by your partner")
    assert "cup -> table" in done_line(s)
    assert "plans, not facts): none" in s
    assert "cup_1: held by your partner" in s  # where it is now is shown separately from the completed plan


# ------------------------------------------------------------ review 00 (GPT 6.2 Sol) cases, full-4
def test_all_is_not_done_while_a_match_is_at_an_unknown_place():
    t = tracker([a("intention", "all cups", "table")])
    assert "cups" not in done_line(t.summary("cup_1: table_5 in dining_room_1\ncup_2: unknown"))


def test_search_for_two_needs_two_found():
    t = tracker([a("request", "both cups", "none", "search")])
    assert "cups" not in done_line(t.summary("cup_1: table_5 in dining_room_1"))
    assert "both cups" in done_line(t.summary("cup_1: table_5 in dining_room_1\ncup_2: shelf_2 in kitchen_1"))


def test_furniture_id_in_target_must_match_exactly():
    t = tracker([a("intention", "cushion", "cabinet_2")])
    assert "cushion" not in done_line(t.summary("cushion_0: cabinet_1 in kitchen_1"))
    assert "cushion -> cabinet_2" in done_line(t.summary("cushion_0: cabinet_2 in kitchen_1"))


def test_search_plan_does_not_cancel_move_plan_but_handoff_does():
    t = tracker([a("intention", "cup", "table")], "I'll move the cup to the table.")
    say(t, [a("intention", "cup", "kitchen", "search")], "I'll look for the cup in the kitchen.", 4)
    s = t.summary("cup_1: unknown")
    assert "cup -> table" in s and "look for cup in kitchen" in s
    say(t, [a("request", "cup", "table")], "Could you move the cup to the table instead?", 6)
    s = t.summary("cup_1: unknown")
    assert "Requests to you, not seen done: cup -> table" in s and "plans, not facts): look for cup in kitchen" in s


def test_memory_keeps_last_sighting_with_time():
    t = tracker([a("intention", "cup", "table")])
    t.summary("cup_1: counter_2 in kitchen_1", step=100)
    s = t.summary("cup_1: unknown", step=300)
    assert "cup_1: last seen by you at counter_2 in kitchen_1 (step 100)" in s


def test_negative_evidence_search_explored_without_finding():
    t = tracker([a("request", "bees", "kitchen", "search")], step=2)
    t.note_explored("kitchen_1", 50)
    s = t.summary("toy_bee_1: table_10 in living_room_1", step=60)
    assert "Searched, not found" in s and "look for bees in kitchen (step 50)" in s and "not seen done: none" in s
    t2 = tracker([a("request", "bees", "kitchen", "search")], step=80)
    t2.note_explored("kitchen_1", 50)  # explored BEFORE the request: not evidence about it
    assert "Searched, not found" not in t2.summary("toy_bee_1: table_10 in living_room_1", step=90)
