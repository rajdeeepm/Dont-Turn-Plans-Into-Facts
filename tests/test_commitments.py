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


def test_v51_split_same_message_and_search_grounding():
    t = CommitmentTracker(mode="v5")
    t.add(3, "task receiver", "I'll find the kettle, potato, and spatula. Could you check the kitchen for them?",
          [{"act_type": "intention", "kind": "search", "object": "kettle, potato, and spatula", "location": "none"},
           {"act_type": "request", "kind": "search", "object": "kettle, potato, and spatula", "location": "kitchen"}])
    assert sorted(c.object for c in t.partner_plans()) == ["kettle", "potato", "spatula"]
    assert len(t.requests()) == 3  # acts of one message do not retract each other
    descr = "kettle_3: counter_2 in kitchen_1\npotato_1: table_4 in dining_room_1"
    st = {c.object: done for c, done, _ in t.status(descr)}
    assert st == {"kettle": True, "potato": True, "spatula": False}  # search plan = found


def test_v51_furniture_and_vague_entries_never_gate():
    t = CommitmentTracker(mode="v5")
    t.add(2, "task giver", "I'll check the bedroom table. You move the items.",
          [{"act_type": "intention", "kind": "search", "object": "bedroom table", "location": "bedroom"},
           {"act_type": "request", "kind": "move", "object": "items", "location": "living room table"}])
    assert t.on_decision("Done", "cup_2: table_10 in living_room_1") is None


def test_v51_unfulfilled_request_gates_done():
    t = CommitmentTracker(mode="v5")
    t.add(2, "task giver", "Could you put the phone on the bed?",
          [{"act_type": "request", "kind": "move", "object": "phone", "location": "bed"}])
    fb = t.on_decision("Done", "phone_1: table_10 in living_room_1")
    assert fb and "partner asked YOU" in fb and "phone" in fb
    assert t.on_decision("Done", "phone_1: bed_3 in bedroom_1") is None  # done once observed


def test_v5gate_parses_silently_but_gates():
    t = CommitmentTracker(mode="v5gate")
    t.parse = lambda source, text: [{"act_type": "intention", "kind": "move", "object": "cushion",
                                     "location": "living room chair"}]
    out = t.render([{"step": 2, "source": "task giver", "content": "I'll move the cushion."}])
    assert "speech acts" not in out and "Division of labour" not in out  # stock rendering
    assert [c.object for c in t.partner_plans()] == ["cushion"]
    assert t.on_decision("Done", OBJ) and "cushion" in t.on_decision("Done", OBJ)


def test_refers_to_plurals_and_categories():
    from p2f.partnr.commitments import refers_to
    assert refers_to("toy_bee_1", "bees") and refers_to("toy_food_2", "the two toy foods")
    assert refers_to("toy_food_1", "toys") and refers_to("plant_saucer_3", "the plant saucer")
    assert refers_to("cushion_0", "cushions") and refers_to("box_4", "boxes")
    assert not refers_to("plant_saucer_3", "toy airplane") and not refers_to("cup_2", "mug")
    assert not refers_to("toy_food_1", "bees")


def test_gate_sees_plural_partner_object_at_target():
    t = CommitmentTracker(mode="v5")
    t.add(2, "task giver", "I will move the bees to the bed.",
          [{"act_type": "intention", "kind": "move", "object": "bees", "location": "bed"}])
    assert t.on_decision("Done", "toy_bee_1: bed_3 in bedroom_1") is None  # observed: no false alarm
    fb = t.on_decision("Done", "toy_bee_1: table_5 in kitchen_1")
    assert fb and "toy_bee_1 is on table_5" in fb
