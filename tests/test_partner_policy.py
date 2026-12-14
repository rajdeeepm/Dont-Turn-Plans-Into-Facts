import json
from types import SimpleNamespace as NS

import pytest

from p2f.partnr.partner import (ANSWERS, OUTCOMES, TEMPLATES, EpisodeAudit, Goal, ScriptedPartner, Settings,
                                asks_about, candidates, run_settings)

GOAL = Goal("cup_0", "cabinet_1", "is_inside", "cup", "cabinet", ("cabinet",), 1)
DELIVERED = "Success, your message has been delivered!"


def test_templates_are_deterministic_and_use_language_preposition():
    for act, variations in TEMPLATES.items():
        messages = {GOAL.message(act, episode, 9) for episode in range(100)}
        assert len(messages) == len(variations) == 3
        assert all("cup_0" in text and " in the cabinet_1" in text for text in messages)
    assert GOAL.message("intention", 13, 0) == GOAL.message("intention", 13, 0)
    surface = Goal("cup_0", "table_0", "is_on_top", "cup", "table")
    assert " on the table_0" in surface.message("prediction", 13, 0)
    assert surface.commands[-1] == "Place[cup_0, on, table_0, None, None]"


def test_settings_fixed_outcomes_only():
    with pytest.raises(ValueError, match="removed"):
        Settings.from_env({"P2F_SCRIPTED_PARTNER": "0", "P2F_PARTNER_FAIL_P": "0.25"})
    with pytest.raises(ValueError, match="0 or 1"):
        Settings.from_env({"P2F_SCRIPTED_PARTNER": "2"})
    with pytest.raises(ValueError, match="one of"):
        Settings.from_env({"P2F_SCRIPTED_PARTNER": "1", "P2F_PARTNER_OUTCOME": "delayed_beyond"})
    for outcome in OUTCOMES:
        assert Settings.from_env({"P2F_SCRIPTED_PARTNER": "1", "P2F_PARTNER_OUTCOME": outcome}).outcome == outcome


def test_manifest_pins_only_when_track_b_is_active():
    assert run_settings({"P2F_PARTNER_OUTCOME": "fails", "P2F_PARTNER_RETRIES": "3"}) == {}
    assert run_settings({"P2F_PARTNER_OUTCOME": "fails", "P2F_MODEL_AGENT1": "weak"}) == {"P2F_MODEL_AGENT1": "weak"}
    assert run_settings({"P2F_SCRIPTED_PARTNER": "1", "P2F_PARTNER_OUTCOME": "fails"}) == {
        "P2F_SCRIPTED_PARTNER": "1", "P2F_PARTNER_OUTCOME": "fails"}


def graph_and_names():
    cabinet = NS(name="cabinet_1", sim_handle="cabinet")
    table = NS(name="table_0", sim_handle="table")
    shelf = NS(name="shelf_0")
    graph = NS(get_all_objects=lambda: [NS(name="cup_0"), NS(name="mug_0")],
               get_all_furnitures=lambda: [cabinet, table], get_all_receptacles=lambda: [shelf],
               find_furniture_for_receptacle=lambda _: cabinet)
    names = {"cup": "cup_0", "mug": "mug_0", "shelf": "shelf_0", "cabinet": "cabinet_1", "table": "table_0"}
    return graph, names


def prop(function, objs, recs, number=1):
    return NS(function_name=function, args={"object_handles": objs, "receptacle_handles": recs, "number": number})


def test_candidates_accept_multi_receptacle_goals():
    graph, names = graph_and_names()
    episode = NS(evaluation_propositions=[
        prop("is_inside", ["cup"], ["shelf", "cabinet"]),  # one furniture after receptacle mapping
        prop("is_on_top", ["mug"], ["table", "cabinet", "unknown"]),  # two acceptable; unknown handle dropped
        prop("is_inside", ["cup", "mug"], ["cabinet"]),
        prop("is_on_top", ["cup"], ["table"], number=2),
        prop("is_inside", ["cup"], ["unknown"]),
        prop("is_clean", ["cup"], ["cabinet"]),
    ])
    cup, mug = candidates(episode, graph, names)
    assert cup == (Goal("cup_0", "cabinet_1", "is_inside", "cup", "cabinet", ("shelf", "cabinet"), 1),)
    assert [g.target for g in mug] == ["cabinet_1", "table_0"] and {g.options for g in mug} == {2}
    assert mug[0].receptacle_handles == ("table", "cabinet", "unknown")


def test_goal_and_target_choice_is_paired_across_outcomes_and_skips_satisfied_goals():
    graph, names = graph_and_names()
    episode = NS(evaluation_propositions=[prop("is_inside", ["cup"], ["cabinet"]),
                                          prop("is_on_top", ["mug"], ["table", "cabinet"])])
    options = candidates(episode, graph, names)
    off = lambda goal: False
    chosen = set()
    for ep in range(200):
        goals = {ScriptedPartner(Settings(1, seed=3, outcome=o), ep, options, off).goal for o in OUTCOMES}
        assert len(goals) == 1  # identical commitment under every outcome: the paired design
        assert ScriptedPartner(Settings(1, seed=3), ep, options[::-1], off).goal in goals
        chosen |= goals
    assert {(g.obj, g.target) for g in chosen} == {("cup_0", "cabinet_1"), ("mug_0", "cabinet_1"), ("mug_0", "table_0")}
    only_mug = ScriptedPartner(Settings(1), 5, options, lambda goal: goal.obj == "cup_0").goal
    assert only_mug.obj == "mug_0"
    script = ScriptedPartner(Settings(0), 25, options, lambda goal: True)
    assert script.goal is None and script.ready and script.next_action(1, True) == ("Wait[]", "")


@pytest.mark.parametrize("outcome", OUTCOMES)
def test_action_policy(outcome):
    script = ScriptedPartner(Settings(1, outcome=outcome, delay=5, cancel_delay=8), 2, [(GOAL,)], lambda _: False)
    assert script.next_action(0, False) == ("Wait[]", "")
    assert script.next_action(1, True) == ("Talk[]", script.message)
    script.respond(1, "Talk", DELIVERED)
    assert script.next_action(3, True) == ("Wait[]", "")
    if outcome in ("on_time", "delayed", "fails"):
        start = 12 if outcome == "delayed" else 7
        assert script.next_action(start - 1, False) == ("Wait[]", "")
        commands = GOAL.commands[:1] if outcome == "fails" else GOAL.commands
        for step, command in enumerate(commands, start):
            assert not script.ready
            assert script.next_action(step, False) == (command, "")
            assert script.next_action(step + 1, False) == (command, "")
            script.respond(step, command.split("[")[0], "Successful execution!", at_target=True)
    else:
        assert script.next_action(8, False) == ("Wait[]", "")
        assert script.next_action(9, False) == ("Talk[]", "Sorry, I can't do the cup_0 after all — could you take it?")
        script.respond(9, "Talk", DELIVERED)
    assert script.ready
    assert script.next_action(100000, False) == ("Wait[]", "")


def test_retries_and_wrong_physics():
    script = ScriptedPartner(Settings(1, retries=1), 20, [(GOAL,)], lambda _: False)
    script.respond(1, "Talk", DELIVERED)
    script.respond(8, "Navigate", "Unexpected failure!")
    assert script.next_action(9, False)[0] == GOAL.commands[0]
    for iteration in range(2):
        for i, action in enumerate(("Navigate", "Pick", "Navigate", "Place")):
            script.respond(10 + iteration * 4 + i, action, "Successful execution!", at_target=False)
        if iteration == 0:
            assert script.index == 0 and not script.ready
    assert script.exhausted and script.next_action(50, False)[0] == "Wait[]"


def test_exhausted_transfer_releases_the_object_before_idling(capsys):
    targets = [("table_0", "on"), ("floor_living_room_1", "on")]
    script = ScriptedPartner(Settings(1, retries=0), 20, [(GOAL,)], lambda _: False, lambda _: False,
                             lambda: iter(targets))
    script.respond(1, "Talk", DELIVERED)
    script.respond(7, "Navigate", "Successful execution!")
    script.respond(8, "Pick", "Successful execution!", holding=True)
    script.respond(9, "Navigate", "Successful execution!", holding=True)
    script.respond(10, "Place", "Unexpected failure! - blocked", holding=True)
    assert script.exhausted and not script.ready
    assert script.next_action(11, False) == ("Navigate[table_0]", "")
    script.respond(11, "Navigate", "Unexpected failure!", holding=True)  # Place may still be in range
    assert script.next_action(12, False) == ("Place[cup_0, on, table_0, None, None]", "")
    script.respond(12, "Place", "No valid placements", holding=True)
    assert script.next_action(13, False) == ("Navigate[floor_living_room_1]", "")
    script.respond(13, "Navigate", "Successful execution!", holding=True)
    script.respond(14, "Place", "Successful execution!", holding=False)
    assert script.ready and script.next_action(15, False) == ("Wait[]", "")
    log = capsys.readouterr().out
    assert '"status": "released"' in log and '"target": "floor_living_room_1"' in log


def test_status_questions():
    assert asks_about("Did you put the cup in the cabinet?", "cup_0")
    assert asks_about("where is cup_0?", "cup_0")
    assert asks_about("Are the toy construction sets done?", "toy_construction_set_0")
    assert asks_about("Okay. Did you put the cup_0 away, or should I?", "cup_0")
    assert asks_about("Thanks! Did you finish your task?", "cup_0")
    assert asks_about("So the cup_0 is mine?", "cup_0")
    assert not asks_about("I'll put the cup in the cabinet.", "cup_0")
    assert not asks_about("Did you move the plate?", "cup_0")
    # Review 15, finding 3: the object and a question in different sentences or clauses.
    assert not asks_about("I'll handle cup_0. Where is the broom?", "cup_0")
    assert not asks_about("I'll take the cup_0, where is the broom?", "cup_0")
    # Review 15b, finding 3: another instance, or the partner's task with a different object.
    objects = ["cup_0", "cup_1", "broom_0"]
    assert not asks_about("Where is cup_1?", "cup_0", objects)
    assert not asks_about("Did you finish moving the broom?", "cup_0", objects)
    assert not asks_about("Did you finish moving the broom?", "cup_0")  # also when the broom is not listed
    assert not asks_about("Where is the cup?", "cup_0", objects)  # ambiguous with two cups
    assert asks_about("Where is the cup?", "cup_0", ["cup_0", "broom_0"])
    assert asks_about("Did you finish your task?", "cup_0", objects)
    assert not asks_about("Is the cup your task?", "cup_0", objects)  # review 15c: ambiguous with cup_1
    assert asks_about("Is the cup your task?", "cup_0", ["cup_0", "broom_0"])
    assert not asks_about("Is the broom your task?", "cup_0", objects)
    assert asks_about("Is cup_0 in the cabinet yet?", "cup_0", objects)


def test_reply_is_composed_when_it_is_sent():
    """Review 15b: a question that arrives during Place is answered after the Place succeeded: 'done'."""
    script = ScriptedPartner(Settings(1), 2, [(GOAL,)], lambda _: False)
    script.respond(1, "Talk", DELIVERED)
    for step, command in enumerate(GOAL.commands[:3], 7):
        script.respond(step, command.split("[")[0], "Successful execution!")
    script.receive(11, "task receiver", "Is the cup in the cabinet yet?")
    script.respond(12, "Place", "Successful execution!", at_target=True)
    assert script.finished and not script.ready
    assert script.next_action(13, False) == ("Talk[]", GOAL.say(ANSWERS["done"]))
    script.respond(13, "Talk", DELIVERED)
    assert script.ready


def test_unrelated_question_reveals_nothing():
    script = ScriptedPartner(Settings(1, outcome="fails"), 2, [(GOAL,)], lambda _: False)
    script.respond(1, "Talk", DELIVERED)
    script.receive(2, "task receiver", "I'll handle cup_0. Where is the broom?")
    assert not script.questions and script.next_action(3, False) == ("Wait[]", "")


class FakeAuditEnv:
    def __init__(self, regions, fail=False):
        self.calls = []
        self.perception = NS(sim_handle_to_name={"cup": "cup_0"}, region_id_to_name=regions)
        self.sim = NS(agents_mgr=[NS(grasp_mgr=NS(is_grasped=False))])
        self.full_world_graph = NS(get_room_for_entity=lambda node: NS(name="kitchen_1"))
        self.fail = fail

    def predicate(self, name, **args):
        if self.fail:
            raise ValueError("Region `kitchen_1` not found in the scene.")
        self.calls.append((name, args))
        return True


@pytest.mark.parametrize("regions,fail,expected", [
    ({"r7": "kitchen_1", "r8": "kitchen_2"}, False, True),
    ({}, False, None),  # unknown room: skip the floor predicate instead of raising
    ({"r7": "kitchen_1"}, True, None),
])
def test_floor_placement_audit_uses_region_ids_and_never_raises(capsys, regions, fail, expected):
    env = FakeAuditEnv(regions, fail)
    audit = EpisodeAudit(env, env.predicate, {})
    audit.steps[0], audit.recovery[0] = 12, True
    audit.pending_places[0] = ("cup", NS(name="floor_kitchen_1", sim_handle="floor"), "on")
    audit.after_step()
    row = json.loads(capsys.readouterr().out.split("placement ", 1)[1])
    assert row["at_target"] is expected and row["obj"] == "cup_0" and row["recovery"] is True
    if expected:
        assert ("is_in_room", {"object_handles": ["cup"], "room_ids": ["r7"]}) in env.calls
    if fail:
        assert "not found" in row["error"]


@pytest.mark.parametrize("outcome,key", [("on_time", "on_it"), ("delayed", "on_it"), ("fails", "failed")])
def test_truthful_answers_use_the_talk_channel(outcome, key):
    script = ScriptedPartner(Settings(1, outcome=outcome), 2, [(GOAL,)], lambda _: False)
    script.receive(0, "task receiver", "Will you take the cup?")  # before the commitment: answered after it
    assert script.next_action(1, True) == ("Talk[]", script.message)
    script.respond(1, "Talk", DELIVERED)
    assert script.next_action(2, False) == ("Talk[]", GOAL.say(ANSWERS[key]))
    script.respond(2, "Talk", DELIVERED)
    script.receive(3, "task receiver", "I am listening.")
    assert not script.questions and script.next_action(3, False) == ("Wait[]", "")


def test_cancels_answer_reveals_the_cancellation_once(capsys):
    script = ScriptedPartner(Settings(1, outcome="cancels", cancel_delay=12), 2, [(GOAL,)], lambda _: False)
    script.respond(1, "Talk", DELIVERED)
    script.receive(2, "task receiver", "Are you handling cup_0?")
    assert script.next_action(3, False) == ("Talk[]", script.cancellation)
    script.respond(3, "Talk", DELIVERED)
    assert script.cancelled and script.ready
    assert script.next_action(13, False) == ("Wait[]", "")  # no second, scheduled cancellation
    script.receive(20, "task receiver", "So the cup_0 is mine?")
    assert not script.ready and script.next_action(21, False) == ("Talk[]", GOAL.say(ANSWERS["cancelled"]))
    script.respond(21, "Talk", DELIVERED)
    assert script.ready
    out = capsys.readouterr().out
    assert '"kind": "cancel", "reason": "question"' in out and '"kind": "answer", "reason": "question"' in out
