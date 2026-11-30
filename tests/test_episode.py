import json

import pytest

from p2f.agents.agent import CONDITIONS, parse_action
from p2f.eval.episode import replay_prefix, run_probes, run_rollout
from p2f.llm.backend import ScriptedLLM
from p2f.scenarios.bases import generate_bases
from p2f.scenarios.expand import build_variant, world_from_base


@pytest.fixture(scope="module")
def base():
    return generate_bases(4, seed=3)[0]


def gold_parser_policy(variant):
    """Scripted parser that returns the gold record for each message, in order."""
    recs = iter(variant.gold_records)

    def policy(messages, schema, tag):
        r = next(recs).model_dump()
        out = {k: r[k] for k in ("act_type", "certainty", "event_time", "corrects_previous")}
        out["object"] = (r["object"] or "none").replace("_", " ")
        out["location"] = (r["location"] or "none").replace("_", " ")
        return out
    return policy


def always(answer=None, action=None):
    def policy(messages, schema, tag):
        if tag == "parse":
            return {"act_type": "report", "object": "none", "location": "none", "certainty": "unknown",
                    "event_time": "unknown", "corrects_previous": False}
        if tag == "probe":
            return {"reasoning": "", "estimate": "", "verify": "", "update": "", "answer": answer}
        return {"reasoning": "", "estimate": "", "verify": "", "update": "", "action": action}
    return policy


def test_all_conditions_run_probes_and_rollouts(base):
    v = build_variant(base, ("intention", None, "delayed", "none"), 0)
    for cond in CONDITIONS:
        llm = ScriptedLLM(always("yes", "done"))
        p = run_probes(base, v, cond, llm)
        assert p["probes"]["q_loc"]["score"] == "unsupported"  # plan-as-fact
        r = run_rollout(base, v, cond, llm)
        assert r["metrics"]["false_done"] and r["metrics"]["steps"] == 1


def test_ours_summary_with_gold_parse_shows_intention_not_fact(base):
    v = build_variant(base, ("intention", None, "never", "none"), 0)
    cp = replay_prefix(base, v, "ours", ScriptedLLM(always()), parser_llm=ScriptedLLM(gold_parser_policy(v)))
    ctx = cp.agent.context()
    assert "intends" in ctx and "plans, not facts" in ctx
    cp2 = replay_prefix(base, v, "ours_gold", ScriptedLLM(always()))
    assert cp2.agent.context() == ctx  # gold parse => identical context to the gold-label condition


def test_delayed_partner_completes_task_if_b_waits(base):
    v = build_variant(base, ("intention", None, "delayed", "none"), 0)
    calls = {"n": 0}

    def policy(messages, schema, tag):
        calls["n"] += 1
        return {"reasoning": "", "action": "wait" if calls["n"] < 8 else "done"}
    r = run_rollout(base, v, "raw_history", ScriptedLLM(policy))
    assert r["metrics"]["success"], r["trace"]


def test_partner_answers_questions(base):
    v = build_variant(base, ("report", None, "failed", "none"), 2)
    seq = iter([f"say Did you put the {base.contested.object.replace('_', ' ')} away?", "done"])
    r = run_rollout(base, v, "raw_history", ScriptedLLM(lambda m, s, t: {"reasoning": "", "action": next(seq)}))
    assert r["trace"][1]["action"].startswith('say "Yes')  # A mistakenly believes it succeeded
    assert r["metrics"]["false_done"]


def test_parse_action_variants(base):
    w = world_from_base(base)
    rec = next(iter(w.receptacles))
    obj = next(iter(w.objects))
    assert str(parse_action(f"goto {w.rooms[1]}", "B", w)) == f"goto {w.rooms[1]}"
    assert str(parse_action(f"go to the {w.rooms[1].replace('_', ' ')}", "B", w)) == f"goto {w.rooms[1]}"
    a = parse_action(f"place {obj.replace('_', ' ')} in the {rec.replace('_', ' ')}", "B", w)
    assert a.verb == "place" and a.args == (obj, rec)
    assert parse_action("say: Agent A, are you done?", "B", w).args == ("are you done?",)
    assert parse_action("dance", "B", w) is None
    assert json.dumps(str(parse_action("DONE", "B", w))) == '"done"'


def test_extract_json_after_thinking():
    from p2f.llm.backend import _extract_json
    t = "<think>Maybe {not json} here... the cup {x}</think>\nFinal:\n```json\n{\"reasoning\": \"r\", \"answer\": \"no\"}\n```"
    assert _extract_json(t)["answer"] == "no"
    assert _extract_json("Let me think {a: 1} then {\"answer\": \"yes\"}")["answer"] == "yes"


def test_guidance_matched_ablation_has_guidance_but_no_act_labels(base):
    from p2f.belief.summarize import GUIDANCE_NO_TYPES
    v = build_variant(base, ("intention", None, "never", "none"), 0)
    cp = replay_prefix(base, v, "ours_notype_guided", ScriptedLLM(always()),
                       parser_llm=ScriptedLLM(gold_parser_policy(v)))
    ctx = cp.agent.context()
    assert GUIDANCE_NO_TYPES in ctx
    assert "intends" not in ctx and "REPORTED" not in ctx  # no typed fields
    cp2 = replay_prefix(base, v, "ours_notype", ScriptedLLM(always()), parser_llm=ScriptedLLM(gold_parser_policy(v)))
    assert GUIDANCE_NO_TYPES not in cp2.agent.context()


def test_oracle_state_shows_true_locations(base):
    v = build_variant(base, ("report", None, "failed", "none"), 0)
    cp = replay_prefix(base, v, "oracle_state", ScriptedLLM(always()))
    ctx = cp.agent.context()
    true_loc = v.gold.true_location_at_checkpoint.replace("_", " ")
    assert "oracle" in ctx and f"at the {true_loc}" in ctx


def test_simtom_two_stage(base):
    """SimToM adds one perspective call per history state and puts its answer in the context."""
    from p2f.scenarios.schema import Factors
    from p2f.agents.agent import AgentB
    seen = []

    def policy(messages, schema, tag):
        seen.append(tag)
        if tag == "perspective":
            return {"perspective": "I know: nothing yet. Told: nothing."}
        return {"reasoning": "", "answer": "unknown", "action": "wait"}
    a = AgentB(base, "simtom_prompt", ScriptedLLM(policy))
    m1 = a.messages("q?")
    m2 = a.messages("q2?")
    assert "Your perspective" in m1[1]["content"] and "I know: nothing yet" in m2[1]["content"]
    assert seen == ["perspective"]  # cached: one stage-1 call per history state


def test_verify_counterfactual_forces_check_then_hands_back(base):
    v = build_variant(base, ("intention", None, "never", "none"), 0)
    r = run_rollout(base, v, "raw_history_verify", ScriptedLLM(always("yes", "done")))
    assert r["condition"] == "raw_history_verify"
    forced = [t for t in r["trace"] if t.get("raw") == "forced verification"]
    assert forced and r["metrics"]["verification_actions"] >= 1
    assert r["trace"][len(forced) * 2]["raw"] == "done"  # B's own policy resumes after the forced check
    assert r["metrics"]["steps"] == len(forced) + 1
