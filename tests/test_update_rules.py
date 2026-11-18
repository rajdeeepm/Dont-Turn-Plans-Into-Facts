"""One test per update rule in proposal Section 2."""

from p2f.belief import update as U
from p2f.belief.store import BeliefState
from p2f.belief.summarize import summarize
from p2f.scenarios.schema import SpeechActRecord


def rec(act, loc="cabinet", corr=False):
    return SpeechActRecord(act_type=act, object="cup", location=loc, corrects_previous=corr)


def seen_cup_on_counter():
    s = BeliefState()
    U.observe(s, 0, {"counter": ["cup"]})
    return s


def test_intention_prediction_request_do_not_change_world_state():
    for act in ("intention", "prediction", "request"):
        s = seen_cup_on_counter()
        U.apply_message(s, rec(act), "A", 3, "msg")
        assert s.world["cup"].location == "counter" and s.world["cup"].status == "observed"
        assert s.partner[-1].kind == act and s.partner[-1].status == "pending"


def test_report_creates_reported_world_belief():
    s = seen_cup_on_counter()
    U.apply_message(s, rec("report"), "A", 3, "I put the cup in the cabinet.")
    b = s.world["cup"]
    assert (b.location, b.status, b.source) == ("cabinet", "reported", "A")
    assert b.last_observed == ("counter", 0)


def test_observation_confirms_report():
    s = seen_cup_on_counter()
    U.apply_message(s, rec("report"), "A", 3, "x")
    U.observe(s, 5, {"cabinet": ["cup"]})
    assert s.world["cup"].status == "observed" and s.partner[-1].status == "fulfilled"


def test_observation_overrides_report():
    s = seen_cup_on_counter()
    U.apply_message(s, rec("report"), "A", 3, "x")
    U.observe(s, 5, {"cabinet": []})
    b = s.world["cup"]
    assert b.location is None and b.status == "observed_absent" and "cabinet" in b.absent_from
    assert s.partner[-1].status == "contradicted"


def test_observation_fulfills_pending_intention():
    s = seen_cup_on_counter()
    U.apply_message(s, rec("intention"), "A", 3, "x")
    U.observe(s, 6, {"cabinet": ["cup"]})
    assert s.partner[-1].status == "fulfilled"


def test_inference_is_tentative_and_does_not_override_report():
    s = seen_cup_on_counter()
    U.apply_message(s, rec("inference"), "A", 3, "x")
    assert s.world["cup"].status == "inferred"
    s2 = seen_cup_on_counter()
    U.apply_message(s2, rec("report", "drawer"), "A", 3, "x")
    U.apply_message(s2, rec("inference", "cabinet"), "A", 4, "y")
    assert s2.world["cup"].location == "drawer" and s2.world["cup"].status == "reported"


def test_correction_retracts_report_and_applies_new_location():
    s = seen_cup_on_counter()
    U.apply_message(s, rec("report"), "A", 3, "x")
    U.apply_message(s, rec("correction", "counter", corr=True), "A", 4, "still on counter")
    assert s.world["cup"].location == "counter" and s.world["cup"].status == "corrected"
    assert s.partner[0].status == "retracted"


def test_retraction_with_request_clears_reported_belief():
    s = seen_cup_on_counter()
    U.apply_message(s, rec("intention"), "A", 3, "x")
    U.apply_message(s, rec("request", corr=True), "A", 8, "won't do it, can you?")
    assert s.partner[0].status == "retracted"
    assert s.partner[-1].kind == "request" and s.partner[-1].status == "pending"
    assert s.world["cup"].location == "counter"


def test_summary_flags_plans_and_unverified_beliefs():
    s = seen_cup_on_counter()
    U.apply_message(s, rec("intention"), "A", 3, "x")
    text = summarize(s, ["cup"])
    assert "OBSERVED" in text and "intends" in text and "plans, not facts" in text
    U.apply_message(s, rec("report"), "A", 5, "y")
    text = summarize(s, ["cup"])
    assert "REPORTED completing" in text and "Not confirmed by your own observation" in text


def test_own_pick_puts_object_in_hand_and_place_resolves_it():
    s = seen_cup_on_counter()
    U.apply_message(s, rec("correction", "counter", corr=True), "A", 3, "still on counter")
    U.hold(s, 5, "cup")
    assert s.world["cup"].location == U.HAND and s.world["cup"].status == "observed"
    assert "in YOUR HAND" in summarize(s, ["cup"])
    U.observe(s, 7, {"cabinet": ["cup"]})
    assert s.world["cup"].location == "cabinet"
