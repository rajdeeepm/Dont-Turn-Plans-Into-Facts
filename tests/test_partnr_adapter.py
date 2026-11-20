"""Ledger logic of the embodied (PARTNR / EnactToM) speech-act adapter, with a scripted parser."""

from p2f.partnr.adapter import SpeechActDialogue, render_enacttom, same_entity


def scripted(acts):
    d = SpeechActDialogue(base_url="", model="")
    it = iter(acts)
    d.parse = lambda source, text, entities: next(it)
    return d


def rec(act, obj="none", loc="none", corr=False):
    return {"act_type": act, "object": obj, "location": loc, "corrects_previous": corr}


def test_same_entity():
    assert same_entity("fridge", "fridge_84") and same_entity("the box", "box_3")
    assert not same_entity("none", "box") and not same_entity("cup", "bench")


def test_report_fulfils_plan_across_instance_ids():
    d = scripted([rec("intention", "fridge", "kitchen"), rec("report", "fridge_84", "kitchen")])
    d.render_messages([{"from": 1, "message": "I will open the fridge."}])
    out = d.render_messages([{"from": 1, "message": "I have opened fridge_84."}])
    assert d.ledger[0].status == "retracted"
    assert "NOT yet done (do not treat as facts; if still pending when you are free, ask or do it yourself): none" in out
    assert "not verified yourself" in out and "fridge_84" in out.splitlines()[-1]


def test_correction_retracts_only_same_speaker():
    d = scripted([rec("intention", "box", "bench"), rec("intention", "box", "shelf"),
                  rec("correction", "box", "table", True)])
    d.render_messages([{"from": 1, "message": "I'll put the box on the bench."},
                       {"from": 2, "message": "I'll put the box on the shelf."}])
    d.render_messages([{"from": 1, "message": "Actually, the box goes on the table."}])
    assert [e.status for e in d.ledger] == ["retracted", "active", "active"]


def test_prompt_condition_is_stock_text_plus_reminder():
    out = render_enacttom({}, 0, [{"from": 2, "message": "I'll grab it."}], "prompt")
    assert out.startswith("Agent_2 said: I'll grab it.\n(Note:")


def test_protocol_filler_is_not_typed():
    d = scripted([rec("intention", "box", "bench")])
    out = d.render([{"step": 1, "source": "task giver", "content": "I am listening."},
                    {"step": 2, "source": "task giver", "content": "I'll put the box on the bench."}])
    assert len(d.ledger) == 1 and "I am listening." in out.splitlines()[0] and "speech act" not in out.splitlines()[0]


def test_ledger_repeated_only_when_changed():
    d = scripted([rec("intention", "box", "bench")])
    first = d.render([{"step": 1, "source": "task giver", "content": "I'll put the box on the bench."}])
    again = d.render([{"step": 3, "source": "task giver", "content": "I am listening."}])
    assert "Partner plans NOT yet done" in first and "Partner plans NOT yet done" not in again
    assert "unchanged since your last update" in again
