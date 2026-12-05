from p2f.partnr.full_belief import ADVICE_ONLY, EVU, FullBelief

OBJ = "cushion_0: chair_17 in bedroom_1\ntoy_bee_1: table_10 in living_room_1\nphone_2: held by you"


def a(act, obj, loc="none", kind="move"):
    return {"act_type": act, "kind": kind, "object": obj, "location": loc}


def make(acts, mode="full", text="I'll move the cushion. Could you move the bees?"):
    t = FullBelief(mode=mode)
    t.parse = lambda s, x: acts
    out = t.ingest([{"step": 2, "source": "task giver", "content": text}])
    assert out == f'Step 2, task giver:""{text}""'  # the dialogue itself never changes
    return t


def test_mixed_message_keeps_both_acts_and_observation_clears_them():
    t = make([a("intention", "cushion", "living room chair"), a("request", "bees", "bed")])
    s = t.summary(OBJ, step=3)
    assert "NOT yet seen done (these are plans, not facts): cushion -> living room chair" in s and "not seen done: bees -> bed" in s
    s = t.summary(OBJ.replace("chair_17 in bedroom_1", "chair_2 in living_room_1").replace("table_10 in living_room_1", "bed_1 in bedroom_1"), step=4)
    assert "Already done (you saw it): cushion -> living room chair; bees -> bed" in s
    assert "plans, not facts): none" in s and "not seen done: none" in s and "wait idly" not in s


def test_move_without_place_stays_pending_search_clears_when_found():
    t = make([a("intention", "cushion"), a("intention", "bees", "kitchen", "search"), a("intention", "phone", "none", "search")])
    s = t.summary(OBJ)  # full-3: a search with a place needs the object seen there (roadmap bug 3)
    assert "not facts): cushion; look for bees in kitchen" in s and "Already done (you saw it): look for phone" in s


def test_reports_are_claims_until_seen_and_newer_statement_replaces_older():
    t = make([a("report", "cushion", "living room chair")], text="I moved the cushion.")
    assert "have not seen yourself" in t.summary(OBJ) and "(report)" in t.summary(OBJ)
    t.parse = lambda s, x: [a("intention", "the cushion", "bed")]
    t.ingest([{"step": 4, "source": "task giver", "content": "I'll put the cushion on the bed."}])
    s = t.summary(OBJ)  # full-3: a new plan does not cancel a report (roadmap bug 5); a correction does
    assert "cushion -> bed" in s and "cushion -> living room chair (report)" in s
    t.parse = lambda s, x: [a("correction", "cushion", "bed")]
    t.ingest([{"step": 6, "source": "task giver", "content": "Sorry, the cushion is still on the chair."}])
    assert "living room chair" not in t.summary(OBJ)


def test_controls_have_no_act_types():
    t = make([a("intention", "cushion", "bed"), a("request", "bees", "bed")], mode="advice")
    s = t.summary(OBJ)
    assert ADVICE_ONLY in s and "not yet seen done" not in s.lower() and "Requests to you" not in s and "I'll move the cushion" in s
    e = make([], mode="evu")
    assert e.summary(OBJ) == EVU and not e.ledger
    assert FullBelief(mode="full").summary(OBJ) == "" and FullBelief(mode="advice").summary(OBJ) == ""


def test_fillers_and_parser_failure_are_safe():
    t = FullBelief(mode="full")
    t.parse = lambda s, x: []
    t.ingest([{"step": 1, "source": "task giver", "content": "I am listening."}])
    assert t.summary(OBJ) == ""
    t.ingest([{"step": 2, "source": "task giver", "content": "hello"}])
    assert "plans, not facts): none" in t.summary(OBJ) and t.summary("No objects found yet")


def test_acts_without_a_specific_object_are_not_listed():
    t = make([a("intention", "none", "kitchen", "search"), a("request", "items", "bed"), a("report", "none"),
              a("intention", "cushion", "bed")])
    s = t.summary(OBJ)
    assert "not facts): cushion -> bed" in s and "none in" not in s and "items" not in s and "(report)" not in s
    assert "Requests to you, not seen done: none" in s
