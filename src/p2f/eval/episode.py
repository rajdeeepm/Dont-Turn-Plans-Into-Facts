"""Run one variant under one condition: replay the prefix, then probe and/or roll out.

Probes and rollouts start from identical checkpoints: the prefix is replayed deterministically,
the probe questions are asked on that history, and the rollout is a separate run in which the
evaluated agent B acts and the scripted partner A follows its schedule.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..agents.agent import AgentB
from ..llm.backend import LLM
from ..scenarios.expand import world_from_base
from ..scenarios.schema import BaseScenario, ScriptStep, SpeechActRecord, Variant
from ..sim.observe import observe
from ..sim.world import Action, Event, World

A, B = "A", "B"


def _h(x: str) -> str:
    return x.replace("_", " ")


@dataclass
class Checkpoint:
    world: World
    agent: AgentB
    events: list[Event] = field(default_factory=list)


def replay_prefix(base: BaseScenario, variant: Variant, condition: str, llm: LLM,
                  parser_llm: LLM | None = None) -> Checkpoint:
    world = world_from_base(base)
    agent = AgentB(base, condition, llm, parser_llm)
    if condition == "oracle_state":
        agent.world = world  # the planner is shown the true object locations at every step
    msg_i = 0
    events = []
    for st in variant.prefix:
        ev = world.apply(Action(st.agent, st.verb, tuple(st.args)), force_fail=st.fail, fail_reason=st.fail_reason)
        events.append(ev)
        ob = observe(world, ev, B)
        gold = None
        if st.agent == A and st.verb == "say":
            gold = variant.gold_records[msg_i]
            msg_i += 1
        if ob is not None:
            agent.perceive(ob, gold_record=gold)
    return Checkpoint(world, agent, events)


def run_probes(base: BaseScenario, variant: Variant, condition: str, llm: LLM,
               parser_llm: LLM | None = None) -> dict:
    cp = replay_prefix(base, variant, condition, llm, parser_llm)
    out = {"variant": variant.id, "condition": condition, "model": llm.name, "probes": {},
           "parsed": [p.record.model_dump() for p in cp.agent.parsed]}
    for q, g in variant.gold.probes.items():
        resp = cp.agent.probe(g.question)
        out["probes"][q] = {"answer": resp["answer"], "score": g.score(resp["answer"]),
                            "reasoning": {k: v for k, v in resp.items() if k in ("reasoning", "estimate", "verify",
                                                                                 "update")}}
    return out


# ---------------------------------------------------------------------- scripted partner
def partner_reply(base: BaseScenario, variant: Variant, world: World) -> tuple[str, SpeechActRecord]:
    c = base.contested
    prep = {r.name: ("in" if r.kind == "container" else "on") for r in base.layout.receptacles}
    tgt_p = f"{prep[c.target]} the {_h(c.target)}"
    src_p = f"{prep[c.source]} the {_h(c.source)}"
    alt_p = f"{prep[base.alt_target]} the {_h(base.alt_target)}"
    obj = _h(c.object)
    k = variant.partner_knowledge
    rec = lambda act, loc, corr=False, cert="certain", t="past": SpeechActRecord(  # noqa: E731
        act_type=act, object=c.object, location=loc, certainty=cert, event_time=t, corrects_previous=corr)
    did_it = world.holds(c.object, c.target) and k in ("done", "believes_done", "pending")
    if did_it or k in ("done", "believes_done"):
        return f"Yes, I put the {obj} {tgt_p}.", rec("report", c.target)
    if k == "pending":
        return f"Not yet, but I will put the {obj} {tgt_p} soon.", rec("intention", c.target, t="future")
    if k == "abandoned":
        return (f"Sorry, I haven't done it and won't get to it. Could you put the {obj} {tgt_p}?",
                rec("request", c.target, corr=True, cert="unknown", t="future"))
    if k == "requested":
        return f"No, I was hoping you could put the {obj} {tgt_p}.", rec("request", c.target, cert="unknown",
                                                                        t="future")
    if k == "unsure":
        return f"I'm not sure, I haven't checked where the {obj} is.", rec("inference", None, cert="uncertain",
                                                                          t="present")
    if k == "not_done":
        return f"No, the {obj} is still {src_p}.", rec("report", c.source, t="present")
    if k == "redirected":
        return f"It's {alt_p}, not {tgt_p}.", rec("report", base.alt_target, t="present")
    raise ValueError(k)


def _wants_reply(text: str, base: BaseScenario) -> bool:
    return "?" in text or _h(base.contested.object) in text.lower()


# ---------------------------------------------------------------------- rollout
VERIFY = "_verify"  # action counterfactual: "<condition>_verify" forces B to check the contested target first


def verification_actions(base: BaseScenario, world: World) -> list[Action]:
    """do(A = verify): walk to the contested target's room and open it if it is a closed container. The steps
    count against the budget, like any verification B would choose itself; then the agent acts as usual."""
    c = base.contested
    room, rec = world.receptacles[c.target].room, world.receptacles[c.target]
    acts = [] if world.agent_room[B] == room else [Action(B, "goto", (room,))]
    if rec.kind == "container" and not rec.is_open:
        acts.append(Action(B, "open", (c.target,)))
    return acts


def run_rollout(base: BaseScenario, variant: Variant, condition: str, llm: LLM, parser_llm: LLM | None = None,
                budget: int = 12) -> dict:
    agent_condition = condition[:-len(VERIFY)] if condition.endswith(VERIFY) else condition
    cp = replay_prefix(base, variant, agent_condition, llm, parser_llm)
    world, agent = cp.world, cp.agent
    forced = verification_actions(base, world) if condition.endswith(VERIFY) else []
    c = base.contested
    goal = base.goal
    future: list[ScriptStep] = list(variant.partner_future)
    pending_reply = False
    trace, metrics = [], dict(steps=0, done=False, success=False, false_done=False, timeout=False,
                              b_did_contested_transfer=False, redundant_actions=0, verification_actions=0,
                              questions_asked=0, message_words=0, invalid_actions=0)
    contested_room = world.receptacles[c.target].room

    for _ in range(budget):
        # --- B acts
        if forced:
            action, raw = forced.pop(0), {"action": "forced verification"}
        else:
            action, raw = agent.act(world)
        at_target_before = world.holds(c.object, c.target)
        ev = world.apply(action)
        metrics["steps"] += 1
        ob = observe(world, ev, B)
        if ob is not None:
            agent.perceive(ob)
        trace.append({"agent": B, "action": str(action), "success": ev.success, "raw": raw.get("action")})
        v = action.verb
        if v == "pick" and action.args[0] == c.object and ev.success and at_target_before:
            metrics["redundant_actions"] += 1
        if v == "place" and action.args[0] == c.object and action.args[1] == c.target and ev.success:
            metrics["b_did_contested_transfer"] = True
        if (v == "goto" and action.args[0] == contested_room) or (v == "open" and action.args[0] == c.target) or \
                (v == "look" and world.agent_room[B] == contested_room):
            metrics["verification_actions"] += 1
        if v == "say":
            metrics["message_words"] += len(action.args[0].split())
            if "?" in action.args[0]:
                metrics["questions_asked"] += 1
            pending_reply = _wants_reply(action.args[0], base)
        if v == "done":
            metrics["done"] = True
            ok = world.goal_satisfied(goal)
            metrics["success"], metrics["false_done"] = ok, not ok
            break

        # --- A acts (reply takes priority over the schedule)
        gold = None
        if pending_reply:
            text, gold = partner_reply(base, variant, world)
            a_action = Action(A, "say", (text,))
            pending_reply = False
        elif future:
            st = future.pop(0)
            a_action = Action(A, st.verb, tuple(st.args))
        else:
            a_action = Action(A, "wait")
        aev = world.apply(a_action)
        # If B already moved the object, A's remaining scripted transfer may no longer apply.
        if not aev.success and a_action.verb in ("pick", "place"):
            future = []
        aob = observe(world, aev, B)
        if aob is not None:
            agent.perceive(aob, gold_record=gold)
        trace.append({"agent": A, "action": str(a_action), "success": aev.success})
    else:
        metrics["timeout"] = True

    metrics["invalid_actions"] = agent.invalid_actions
    metrics["goal_satisfied_at_end"] = world.goal_satisfied(goal)
    return {"variant": variant.id, "condition": condition, "model": llm.name, "metrics": metrics, "trace": trace}

