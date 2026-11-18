from p2f.sim.observe import observe
from p2f.sim.world import Action, Receptacle, World


def make_world():
    recs = {
        "counter": Receptacle("counter", "kitchen", "surface"),
        "cabinet": Receptacle("cabinet", "kitchen", "container", is_open=False),
        "desk": Receptacle("desk", "office", "surface"),
    }
    return World(rooms=["kitchen", "office"], receptacles=recs, objects={"cup": "counter", "pen": "desk"},
                 agent_room={"A": "kitchen", "B": "office"})


def test_transfer_into_closed_container_requires_open():
    w = make_world()
    assert w.apply(Action("A", "pick", ("cup",))).success
    ev = w.apply(Action("A", "place", ("cup", "cabinet")))
    assert not ev.success and "closed" in ev.reason
    assert w.apply(Action("A", "open", ("cabinet",))).success
    assert w.apply(Action("A", "place", ("cup", "cabinet"))).success
    assert w.holds("cup", "cabinet") and w.holding["A"] is None


def test_cannot_pick_object_in_other_room_or_hidden():
    w = make_world()
    assert not w.apply(Action("A", "pick", ("pen",))).success  # pen is in the office
    w.objects["cup"] = "cabinet"
    assert not w.apply(Action("A", "pick", ("cup",))).success  # hidden in closed cabinet


def test_forced_failure_has_no_effect():
    w = make_world()
    ev = w.apply(Action("A", "pick", ("cup",)), force_fail=True, fail_reason="it slipped")
    assert not ev.success and ev.forced_failure
    assert w.holds("cup", "counter")


def test_observation_is_private_to_room_but_messages_are_not():
    w = make_world()
    ev = w.apply(Action("A", "pick", ("cup",)))
    assert observe(w, ev, "B") is None  # B is in the office
    ev = w.apply(Action("A", "say", ("I'll put the cup in the cabinet.",)))
    ob = observe(w, ev, "B")
    assert ob.message == ("A", "I'll put the cup in the cabinet.")


def test_goto_describes_room_and_hides_closed_contents():
    w = make_world()
    w.objects["cup"] = "cabinet"
    ev = w.apply(Action("B", "goto", ("kitchen",)))
    ob = observe(w, ev, "B")
    assert "cabinet (closed)" in ob.text
    assert ob.seen["cabinet"] is None and ob.seen["counter"] == []
    ev = w.apply(Action("B", "open", ("cabinet",)))
    ob = observe(w, ev, "B")
    assert ob.seen == {"cabinet": ["cup"]}


def test_witnessed_partner_action():
    w = make_world()
    w.agent_room["B"] = "kitchen"
    w.apply(Action("A", "open", ("cabinet",)))
    w.apply(Action("A", "pick", ("cup",)))
    ev = w.apply(Action("A", "place", ("cup", "cabinet")))
    ob = observe(w, ev, "B")
    assert ob.text == "Agent A puts the cup in the cabinet."
    assert ob.seen == {"cabinet": ["cup"]}
