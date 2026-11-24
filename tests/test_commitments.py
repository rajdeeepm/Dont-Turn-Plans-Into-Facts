from p2f.partnr.commitments import CommitmentTracker, parse_objects, place_matches

OBJ = "cushion_0: chair_17 in bedroom_1\ntoy_construction_set_1: table_10 in living_room_1\nbottle_5: held by you"


def tracker():
    t = CommitmentTracker(mode="v5")
    t.add(2, "task giver", "I'll move the cushion. Could you move the toy?",
          [{"act_type": "intention", "object": "cushion", "location": "living room chair"},
           {"act_type": "request", "object": "toy construction set", "location": "living room table"}])
    return t


def test_parse_objects_and_place():
    o = parse_objects(OBJ)
    assert o["bottle_5"] == "held by you"
    assert place_matches("chair_28 in living_room_1", "living room chair")
    assert not place_matches("chair_17 in bedroom_1", "living room chair")
    assert not place_matches("chair_17 in bedroom_1", "none")


def test_done_gate_fires_on_unverified_partner_plan_then_caps():
    t = tracker()
    fb = t.on_decision("Done", OBJ)
    assert fb and "cushion" in fb and "NOT observed" in fb
    assert t.on_decision("Done", OBJ)
    assert t.on_decision("Done", OBJ) is None  # MAX_GATES


def test_done_passes_when_observed():
    t = tracker()
    assert t.on_decision("Done", OBJ.replace("chair_17 in bedroom_1", "chair_28 in living_room_1")) is None


def test_wait_gate_needs_streak_and_resets():
    t = tracker()
    assert t.on_decision("Wait", OBJ) is None and t.on_decision("Wait", OBJ) is None
    assert t.on_decision("Navigate", OBJ) is None
    assert t.on_decision("Wait", OBJ) is None and t.on_decision("Wait", OBJ) is None
    assert "not a guarantee" in t.on_decision("Wait", OBJ)


def test_dedup_and_check_control():
    t = tracker()
    t.add(4, "task giver", "Could you move the cushion?",
          [{"act_type": "request", "object": "cushion", "location": "living room chair"}])
    assert [c.object for c in t.partner_plans()] == []
    c = CommitmentTracker(mode="check")
    assert "Before finishing" in c.on_decision("Done", OBJ)
