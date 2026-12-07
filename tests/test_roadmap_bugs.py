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
    t.summary("cushion_0: held by your partner\ncushion_1: couch_2 in living_room_1", step=3)  # full-8: seen elsewhere first
    s = t.summary("cushion_0: bed_1 in bedroom_1\ncushion_1: couch_2 in living_room_1", step=4)
    assert "cushion" not in done_line(s)
    assert "both cushions -> bedroom" in s
    s = t.summary("cushion_0: bed_1 in bedroom_1\ncushion_1: chair_3 in bedroom_1", step=5)
    assert "both cushions -> bedroom" in done_line(s)


def test_bug1_plural_without_number_needs_every_seen_match():
    t = tracker([a("intention", "the cushions", "bedroom")])
    assert "cushion" not in done_line(t.summary("cushion_0: bed_1 in bedroom_1\ncushion_1: couch_2 in living_room_1"))


def test_bug2_instance_id_is_kept():
    t = tracker([a("intention", "cushion_2", "cabinet")])
    s = t.summary("cushion_1: cabinet_3 in kitchen_1\ncushion_2: chair_4 in living_room_1", step=3)
    assert "cushion" not in done_line(s)
    assert "cushion_2: chair_4 in living_room_1, OBSERVED" in s and "cushion_1:" not in s
    assert "cushion_2 -> cabinet" in done_line(t.summary("cushion_2: cabinet_3 in kitchen_1", step=4))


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
    t.summary("cup_1: counter_2 in kitchen_1", step=3)  # full-8: a move is done only after the cup was seen elsewhere
    assert "cup -> table" in done_line(t.summary("cup_1: table_5 in dining_room_1", step=4))
    s = t.summary("cup_1: held by your partner", step=5)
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
    assert "cushion" not in done_line(t.summary("cushion_0: cabinet_1 in kitchen_1", step=3))
    assert "cushion -> cabinet_2" in done_line(t.summary("cushion_0: cabinet_2 in kitchen_1", step=4))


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


# ------------------------------------------------------------ review 01 (GPT 6.2 Sol) cases, full-5
def test_phone_matches_cellphone_and_mug_matches_cup():
    t = tracker([a("request", "phone", "living room", "search")])
    assert "look for phone in living room" in done_line(t.summary("cellphone_0: table_15 in living_room_1"))
    t = tracker([a("intention", "mug", "table")])
    t.summary("cup_3: held by your partner", step=3)
    assert "mug -> table" in done_line(t.summary("cup_3: table_5 in dining_room_1", step=4))


def test_search_for_all_needs_every_match_found():
    t = tracker([a("request", "all cups", "none", "search")])
    assert "cups" not in done_line(t.summary("cup_1: table_5 in dining_room_1\ncup_2: unknown"))


def test_every_id_in_target_must_match():
    t = tracker([a("intention", "cushion", "cabinet_2 in kitchen_9")])
    assert "cushion" not in done_line(t.summary("cushion_0: cabinet_2 in kitchen_1"))


def test_late_older_act_does_not_retract_newer_and_ids_match_names():
    t = tracker([a("request", "cup", "table")], "Could you move the cup?", step=6)
    say(t, [a("intention", "cup", "table")], "I'll move the cup.", 4)  # older message arriving late
    assert [c.status for c in t.ledger if c.act == "request"] == ["active"]
    t = tracker([a("intention", "cup", "table")], "I'll move the cup to the table.")
    say(t, [a("correction", "cup_1", "shelf")], "Sorry, cup_1 goes to the shelf.", 4)
    assert [c.status for c in t.ledger if c.act == "intention"] == ["retracted"]


def test_target_already_true_when_said_is_not_completion():
    t = FullBelief(mode="full")
    t.summary("cup_1: table_5 in dining_room_1", step=1)  # seen on the table before anything was said
    t.parse = lambda s, x: [a("intention", "cup", "table")]
    t.ingest([{"step": 2, "source": "task giver", "content": "I'll move the cup to the table."}])
    s = t.summary("cup_1: table_5 in dining_room_1", step=3)
    assert "cup" not in done_line(s) and "Already true when it was said" in s


def test_remembered_object_stays_listed_when_map_drops_it():
    t = tracker([a("intention", "cup", "table")])
    t.summary("cup_1: counter_2 in kitchen_1", step=10)
    assert "cup_1: last seen by you at counter_2 in kitchen_1 (step 10)" in t.summary("No objects found yet", step=20)


def test_negative_evidence_needs_same_room_id_and_no_sighting_there():
    t = tracker([a("request", "bees", "kitchen_2", "search")])
    t.note_explored("kitchen_1", 50)
    assert "Searched, not found" not in t.summary("toy_bee_1: table_10 in living_room_1", step=60)
    t = tracker([a("request", "both cups", "kitchen", "search")])
    t.note_explored("kitchen_1", 50)
    assert "Searched, not found" not in t.summary("cup_1: counter_3 in kitchen_1", step=60)


def test_null_act_from_parser_is_dropped():
    t = FullBelief(mode="full")

    class R:  # a fake OpenAI response with {"acts": [null]}
        class C:
            finish_reason = "stop"
            class message:  # noqa: N801
                content = '{"acts": [null]}'
        choices = [C]

    class L:
        class chat:  # noqa: N801
            class completions:  # noqa: N801
                @staticmethod
                def create(**k):
                    return R
    t._client = L
    assert t.parse("task giver", "hello") == []


def test_state_oracle_mode_shows_true_locations_only():
    t = FullBelief(mode="state")
    t.parse = lambda s, x: (_ for _ in ()).throw(AssertionError("state mode must not parse"))
    out = t.ingest([{"step": 2, "source": "task giver", "content": "I'll move the cup."}])
    assert out == 'Step 2, task giver:""I\'ll move the cup.""' and not t.ledger
    s = t.summary("cup_1: table_5 in dining_room_1\nbox_2: shelf_1 in kitchen_1", step=3)
    assert "true state" in s and "cup_1: table_5 in dining_room_1" in s and "plan" not in s.lower()


# ------------------------------------------------------------ review 02 cases, full-6
def test_unknown_in_unknown_room_is_not_observed():
    t = tracker([a("request", "cup", "none", "search")])
    s = t.summary("cup_1: unknown in an unknown room")
    assert "OBSERVED" not in s and "look for cup" not in done_line(s)


def test_unchanged_row_keeps_its_first_time():
    t = tracker([a("intention", "cup", "table")])
    t.summary("cup_1: counter_2 in kitchen_1", step=100)
    t.summary("cup_1: counter_2 in kitchen_1", step=200)
    assert "(seen at step 100)" in t.summary("cup_1: counter_2 in kitchen_1", step=300)


def test_row_read_at_message_time_blocks_stale_completion():
    t = FullBelief(mode="full")
    t.observe_descr("cup_1: table_5 in dining_room_1", 1)  # the map already had it there when the plan was said
    t.parse = lambda s, x: [a("intention", "cup", "table")]
    t.ingest([{"step": 2, "source": "task giver", "content": "I'll move the cup to the table."}])
    s = t.summary("cup_1: table_5 in dining_room_1", step=50)
    assert "cup" not in done_line(s) and "Already true when it was said" in s


def test_late_older_act_is_retracted_on_arrival():
    t = tracker([a("request", "cup", "table")], "Could you move the cup?", step=6)
    say(t, [a("intention", "cup", "table")], "I'll move the cup.", 4)
    assert [(c.act, c.status) for c in t.ledger] == [("request", "active"), ("intention", "retracted")]


def test_oracle_label():
    t = tracker([a("intention", "cup", "table")])
    t.oracle = True
    assert "TRUE location (oracle)" in t.summary("cup_1: counter_2 in kitchen_1") and "OBSERVED" not in t.summary("cup_1: counter_2 in kitchen_1")


# ------------------------------------------------------------ manual audit of the smoke test, full-7
def test_target_matched_on_place_words_only():
    t = tracker([a("intention", "the vase", "the table in the bedroom please")])
    t.summary("vase_0: shelf_2 in hallway_1", step=3)
    assert "vase" in done_line(t.summary("vase_0: table_54 in bedroom_1", step=4))


def test_different_table_needs_a_new_place():
    t = FullBelief(mode="full")
    t.observe_descr("vase_0: table_38 in living_room_1", 1)
    t.parse = lambda s, x: [a("intention", "the vase", "a different table in the living room")]
    t.ingest([{"step": 2, "source": "task giver", "content": "I'll move the vase to a different table."}])
    assert "vase" not in done_line(t.summary("vase_0: table_38 in living_room_1", step=10))
    assert "vase" in done_line(t.summary("vase_0: table_39 in living_room_1", step=20))


def test_target_without_place_words_is_no_place():
    t = tracker([a("intention", "the vase", "the rooms", "search")])
    assert "look for the vase" in done_line(t.summary("vase_0: table_54 in bedroom_1"))


def test_relative_all_blocks_on_unknown_match():
    t = FullBelief(mode="full")
    t.observe_descr("cup_1: table_38 in living_room_1\ncup_2: table_38 in living_room_1", 1)
    t.parse = lambda s, x: [a("intention", "all cups", "a different table in the living room")]
    t.ingest([{"step": 2, "source": "task giver", "content": "I'll move all cups to a different table."}])
    assert "cups" not in done_line(t.summary("cup_1: table_39 in living_room_1\ncup_2: unknown", step=9))


# ------------------------------------------------------------ full-8 (spot-check of the s4 smoke, Dec 4)
def test_first_seen_already_at_target_is_not_done():
    """Qwen full_t, episode 370: the partner said it would move the vase to the living room table; the robot first saw
    the vase on that table (where it had been all along) and the block said 'Already done'. Not evidence of a move."""
    t = tracker([a("intention", "vase", "living room table")])
    s = t.summary("vase_0: table_38 in living_room_1", step=3)
    assert "vase" not in done_line(s)
    assert "never seen moved there" in s and "vase -> living room table" in s
    assert "vase -> living room table" in s.split("plans, not facts):")[1].split("\n")[0]  # full-11: still pending


def test_seen_elsewhere_then_at_target_is_done():
    t = tracker([a("intention", "vase", "living room table")])
    t.summary("vase_0: table_38 in living_room_1", step=3)
    t.summary("vase_0: held by your partner", step=4)
    s = t.summary("vase_0: table_38 in living_room_1", step=5)
    assert "vase -> living room table" in done_line(s) and "never seen moved" not in s


def test_known_elsewhere_when_said_then_at_target_is_done():
    t = FullBelief(mode="full")
    t.observe_descr("vase_0: shelf_2 in hallway_1", 1)
    t.parse = lambda s_, x: [a("intention", "vase", "living room table")]
    t.ingest([{"step": 2, "source": "task giver", "content": "I'll move the vase."}])
    assert "vase -> living room table" in done_line(t.summary("vase_0: table_38 in living_room_1", step=3))


# ------------------------------------------------------------ full-9 (review 05, GPT 6.2 Sol)
def _said_with(where: str, obj: str, loc: str):
    t = FullBelief(mode="full")
    t.observe_descr(where, 1)
    t.parse = lambda s_, x: [a("intention", obj, loc)]
    t.ingest([{"step": 2, "source": "task giver", "content": "I'll do it."}])
    return t


def test_already_there_then_leaves_is_pending_then_returns_is_done():
    t = _said_with("vase_0: table_38 in living_room_1", "vase", "living room table")
    s = t.summary("vase_0: table_38 in living_room_1", step=3)
    assert "Already true when it was said" in s and "vase" not in done_line(s)
    s = t.summary("vase_0: held by your partner", step=4)
    assert "vase -> living room table" in s.split("plans, not facts):")[1].split("\n")[0]  # away: pending again
    s = t.summary("vase_0: table_38 in living_room_1", step=5)  # back on the very same row it had when said
    assert "vase -> living room table" in done_line(s)


def test_switch_between_two_matching_targets_is_not_a_move():
    t = _said_with("cup_1: table_5 in dining_room_1", "cup", "table")
    s = t.summary("cup_1: table_9 in living_room_1", step=3)
    assert "cup" not in done_line(s)


def test_both_one_already_there_one_moved_is_not_done():
    t = _said_with("cup_1: table_5 in dining_room_1\ncup_2: counter_2 in kitchen_1", "both cups", "table")
    s = t.summary("cup_1: table_5 in dining_room_1\ncup_2: table_5 in dining_room_1", step=3)
    assert "cups" not in done_line(s) and "never seen moved there" in s


def test_all_reopens_when_a_new_match_is_found_elsewhere():
    t = _said_with("cup_1: counter_2 in kitchen_1", "all cups", "table")
    assert "cups" in done_line(t.summary("cup_1: table_5 in dining_room_1", step=3))
    s = t.summary("cup_1: table_5 in dining_room_1\ncup_2: shelf_1 in kitchen_1", step=4)
    assert "cups" not in done_line(s)


# ------------------------------------------------------------ full-10 (review 06, GPT 6.2 Sol)
def test_same_table_with_room_missing_is_not_a_move():
    """Review 06: the cup is on the kitchen table when the move is promised; the map briefly drops the room, then
    restores the row. Nothing moved: 'already true', not 'done'."""
    t = _said_with("cup_1: table_5 in kitchen_1", "cup", "kitchen table")
    t.summary("cup_1: table_5 in an unknown room", step=3)
    s = t.summary("cup_1: table_5 in kitchen_1", step=4)
    assert "cup" not in done_line(s) and "Already true when it was said" in s


def test_search_already_true_is_not_done_by_an_unrelated_sighting():
    """Review 06: 'I'll look for a cup in the kitchen' while cup_1 is already seen there; then cup_2 turns up in the
    hallway. Still 'already true when said', not 'done'."""
    for mode in ("full",):
        t = FullBelief(mode=mode)
        t.observe_descr("cup_1: counter_3 in kitchen_1", 1)
        t.parse = lambda s_, x: [a("intention", "a cup", "kitchen", "search")]
        t.ingest([{"step": 2, "source": "task giver", "content": "I'll look for a cup in the kitchen."}])
        s = t.summary("cup_1: counter_3 in kitchen_1\ncup_2: shelf_1 in hallway_1", step=3)
        assert "cup" not in done_line(s) and "Already true when it was said" in s


def test_search_found_after_it_was_said_is_done():
    t = FullBelief(mode="full")
    t.observe_descr("cup_1: shelf_1 in hallway_1", 1)
    t.parse = lambda s_, x: [a("request", "a cup", "kitchen", "search")]
    t.ingest([{"step": 2, "source": "task giver", "content": "Look for a cup in the kitchen."}])
    assert "look for a cup in kitchen" in done_line(t.summary("cup_1: counter_3 in kitchen_1", step=3))


def test_real_move_off_and_back_to_the_same_table_is_done():
    t = _said_with("cup_1: table_5 in kitchen_1", "cup", "kitchen table")
    t.summary("cup_1: held by your partner", step=3)
    assert "cup -> kitchen table" in done_line(t.summary("cup_1: table_5 in kitchen_1", step=4))


def test_relative_move_needs_a_different_spot_not_a_different_row_text():
    t = _said_with("cup_1: table_5 in an unknown room", "cup", "a different table")
    assert "cup" not in done_line(t.summary("cup_1: table_5 in kitchen_1", step=3))
    assert "cup" in done_line(t.summary("cup_1: table_9 in dining_room_1", step=4))


# ------------------------------------------------------------ full-11 (review 07, GPT 6.2 Sol)
def test_all_is_undone_when_a_new_match_turns_up_already_at_the_target():
    t = _said_with("cup_1: shelf_1 in hallway_1", "all cups", "kitchen table")
    t.summary("cup_1: held by your partner", step=3)
    assert "cups" in done_line(t.summary("cup_1: table_5 in kitchen_1", step=4))
    s = t.summary("cup_1: table_5 in kitchen_1\ncup_2: table_5 in kitchen_1", step=5)  # cup_2 never seen moved
    assert "cups" not in done_line(s)


def test_hyphenated_room_in_target_is_kept():
    t = _said_with("cup_1: shelf_1 in hallway_1", "cup", "dining-room table")
    t.summary("cup_1: held by your partner", step=3)
    assert "cup" not in done_line(t.summary("cup_1: table_5 in kitchen_1", step=4))
    assert "cup" in done_line(t.summary("cup_1: table_9 in dining_room_1", step=5))


def test_other_match_already_at_target_keeps_the_plan_pending():
    t = _said_with("cup_1: shelf_1 in hallway_1", "the cup", "kitchen table")
    s = t.summary("cup_1: shelf_1 in hallway_1\ncup_2: table_5 in kitchen_1", step=3)
    assert "cup" not in done_line(s)
    assert "the cup -> kitchen table" in s.split("plans, not facts):")[1].split("\n")[0]


# ------------------------------------------------------------ Stage 4 oracle test (review 09)
def test_masked_state_block_keeps_rows_and_layout_but_hides_locations(monkeypatch):
    objs = "vase_0: table_21 in dining_room_1\ncup_1: held by agent_1"
    true = FullBelief(mode="state").summary(objs, step=1)
    monkeypatch.setenv("P2F_ORACLE_MASK", "1")
    masked = FullBelief(mode="state").summary(objs, step=1)
    assert "table_21" not in masked and "dining_room" not in masked and "held by" not in masked
    assert [l.split(":")[0] for l in true.splitlines()[1:]] == [l.split(":")[0] for l in masked.splitlines()[1:]]
    assert "- vase_0: withheld withheld withheld" in masked and "- cup_1: withheld withheld withheld" in masked
    assert len(true.splitlines()) == len(masked.splitlines())


def test_runner_parses_stage4_arm_names():
    import importlib.util, pathlib
    spec = importlib.util.spec_from_file_location("rpd", pathlib.Path(__file__).parents[1] / "scripts/stage2/run_partnr_dialog.py")
    src = spec.loader.get_source("rpd")
    ns = {}
    exec(src[src.index("def flags"):src.index("def episode_ids")], ns)
    assert ns["flags"]("state3_o_m_n") == ("state3", {"_o", "_m", "_n"})
    assert ns["flags"]("state4_o") == ("state4", {"_o"})
    assert ns["flags"]("raw3") == ("raw3", set())
    assert ns["flags"]("full2_t_o") == ("full2", {"_t", "_o"})


def test_stage4_guards_and_masked_checker():
    import importlib.util, pathlib, pytest
    root = pathlib.Path(__file__).parents[1] / "scripts/stage2"
    src = (root / "run_partnr_dialog.py").read_text()
    ns = {"sys": __import__("sys")}
    exec(src[src.index("def flags"):src.index("def episode_ids")], ns)
    ns["check_arm"]("state3_o_m_n")  # planned arms pass
    ns["check_arm"]("raw3")
    with pytest.raises(SystemExit):
        ns["check_arm"]("full_o_m")  # review 10: _m on a non-state arm is refused
    import sys
    sys.path.insert(0, str(root))
    import s0_oracle_check as oc
    assert oc.arm_flags("state3_o_m_n") == {"_o", "_m", "_n"} and oc.arm_flags("state4_o_n") == {"_o", "_n"}
    good = "[p2f] TRUTH BEGIN\nvase_0: table_2 in hall_1\n[p2f] TRUTH END\n[p2f] BLOCK BEGIN\nWhere ... withheld:\n- vase_0: withheld withheld withheld\n[p2f] BLOCK END"
    assert oc.masked_ok(good) == (1, [])
    n, bad = oc.masked_ok(good.replace("- vase_0: withheld withheld withheld", "- vase_0: table_2 in hall_1"))
    assert bad
