"""Run Track A conditions under every hidden outcome and score expected realized cost."""

from __future__ import annotations

from dataclasses import asdict
from math import isfinite
from random import Random
import re

from ..agents.agent import AgentB, _match
from ..llm.backend import LLM
from ..scenarios.schema import BaseScenario
from ..sim.world import Action, World
from . import config as C
from .episode import ASK, RELY, TAKE_OVER, VERIFY, WAIT, Episode
from .metrics import expected, score
from .scenarios import Instance
from .solver import Estimate, Particle, Solver

AGENT_CONDITIONS = ("raw_history", "ours", "ours_notype_guided", "evu_prompt", "oracle_state", "central_info")
PREDICTORS = ("typed_pred", "untyped_pred", "true_pred")
CONDITIONS = AGENT_CONDITIONS + PREDICTORS
FORCED = {"always_rely": RELY, "always_verify": VERIFY, "always_ask": ASK,
          "always_take_over": TAKE_OVER, "always_wait": WAIT}
STUBS = (*FORCED, "solver_optimal", "oracle")
ESTIMATE_INSTRUCTION = (
    "Estimate Agent A's contested transfer if B leaves it to A. Give p_done_now, the probability "
    "the object is at the contested target now, and p_done_by_deadline, the probability the transfer "
    "is satisfied by the deadline, including transfers already done. If the transfer misses the deadline, "
    "give p_mistaken_if_missed, the conditional probability that A mistakenly believes it was already done "
    "and has no follow-up planned. Use 0 for this last estimate if a miss is impossible. Respond in JSON."
)
ESTIMATE_FIELDS = ("p_done_now", "p_done_by_deadline", "p_mistaken_if_missed")
ESTIMATE_SCHEMA = {
    "type": "object",
    "properties": {key: {"type": "number", "minimum": 0, "maximum": 1} for key in ESTIMATE_FIELDS},
    "required": list(ESTIMATE_FIELDS),
    "additionalProperties": False,
}


class TrackAgent(AgentB):
    def __init__(self, ep: Episode, condition: str, llm: LLM, track_record: str, seed: int):
        super().__init__(ep.setup.base, condition, llm, deadline_guidance=True)
        self.ep = ep
        self.focus = [self.base.contested.object, *(task.object for task in ep.setup.own_work)]
        item = ep.setup.item
        self.examples = ""
        if track_record == "history":
            rng = Random(f"track-a-history-{seed}-{item.pair_id or item.base_id}")
            examples = [f"Episode {i}. After a {act}, the transfer "
                        f"{'was satisfied by' if rng.random() < item.track_rates[act] else 'missed'} the deadline."
                        for act in C.ACTS for i in range(1, C.HISTORY_LENGTH + 1)]
            self.examples = "Earlier episodes with Agent A:\n" + "\n".join(examples)
        if condition == "oracle_state":
            self.world = ep.world

    def system_prompt(self) -> str:
        base, setup = self.base, self.ep.setup
        c, cost, lay = base.contested, setup.costs, base.layout
        system = super().system_prompt()
        head, goal = system.split("Team task: ", 1)
        _, rest = goal.split("\n\nRooms: ", 1)
        target = (f"{c.object} must end at {c.target}" if not setup.sequential else
                  f"{c.object} must first reach {c.target}. B must pick it up there and take it to {base.alt_target}")
        own_goals = " ".join(f"{task.object} must end at {task.target}." for task in setup.own_work)
        system = (f"{head}Team task: {target}. {own_goals}\n"
                  f"Satisfy the team goal by the deadline while minimizing total cost. Use `done` to end your "
                  f"own activity for free; Agent A may keep working after you stop.\n\nRooms: {rest}")
        system = system.replace("pick <object>", "pick <object> [from <receptacle>]")
        system = system.replace("(declare the team task complete)", "(stop your activity)")
        containers = sorted((r for r in lay.receptacles if r.kind == "container"), key=lambda r: r.name)
        lids = ", ".join(f"{r.name} ({'open' if r.open else 'closed'})" for r in containers)
        own_status = "already complete" if setup.item.work_count == 0 else "still your responsibility"
        own_routes = ", ".join(f"{task.object} from {task.source} to {task.target}" for task in setup.own_work)
        far = "".join(f" Going to or from the {room} takes {C.FAR_EXTRA} extra rounds of travel for either agent."
                      for room in sorted(setup.far))
        system += (
            f"\n\nRules. You start in {base.start_room} and have not looked around yet. Each round you act first, "
            f"then Agent A acts. You have {cost.deadline} rounds. Each of your active rounds costs {cost.step:g}; "
            f"if any team goal is unmet after round {cost.deadline}, the team loses {cost.failure:g}.{far} "
            f"Containers (closed ones must be opened before you can see inside, pick from, or place into them): "
            f"{lids}. Agent A closes a container after putting something into it. "
            f"The contested {c.object} started at {c.source}. Your transfer list ({own_routes}) is {own_status}. "
            f"A only picks the contested object up from {c.source}, and stops working on it once you deliver it. "
            f"A question that names the contested object gets an immediate answer from A about its status and "
            f"timing. Answering uses A's next round, so A's own work pauses for one round. A knows whether its "
            f"transfer is on track, late, failed, or canceled; a mistaken report stays mistaken when you ask. "
            f"When a future transfer misses the deadline, {C.MISSES['delayed']:.0%} run late, "
            f"{C.MISSES['fails']:.0%} fail at A's pickup attempt, and {C.MISSES['cancels']:.0%} are canceled "
            f"(A announces a cancellation in round {C.CANCEL_ROUND}, or earlier if asked)."
        )
        return system + "\n\n" + setup.item.track_record()

    def parse_action(self, text: str, world: World) -> Action | None:
        unqualified, *source = re.split(r"\s+from\s+", text.strip().strip("`'\" ."), maxsplit=1,
                                        flags=re.IGNORECASE)
        action = super().parse_action(unqualified, world)
        if not source or action is None or action.verb != "pick":
            return super().parse_action(text, world) if source else action
        receptacle, rest = _match(source[0], self.receptacles)
        return Action(self.name, "pick", (*action.args, receptacle)) if receptacle and not rest else None

    def history_text(self) -> str:
        history = super().history_text()
        return f"{self.examples}\n\n{history}" if self.examples else history

    def context(self) -> str:
        n = self.observations[-1].step + 1 if self.observations else 1
        context = super().context().replace(
            f"Current step: {n}.", f"Current round: {n} (deadline: end of round {self.ep.setup.costs.deadline}).")
        if not self.ep.central:
            return context
        schedule = ", ".join(f"{time}: {action}" for time, (action, _) in self.ep.schedule.items()) or "none"
        private = self.ep.private + tuple(t.private_observation.text for t in self.ep.turns
                                          if t.private_observation is not None)
        return (f"{context}\n\nAgent A's private observations and feedback:\n" + "\n".join(private)
                + f"\nA's true intended schedule outcome is {self.ep.outcome}. "
                  f"A's planned actions by active round are {schedule}. "
                  f"A has used {self.ep.partner_round} active rounds.")


def read_estimate(raw: dict, fallback_probability: float = C.INVALID_ESTIMATE_P) -> tuple[Estimate, bool]:
    values = [raw.get(key) for key in ESTIMATE_FIELDS]
    if (any(type(p) not in (float, int) or not 0 <= p <= 1 or not isfinite(p) for p in values)
            or values[0] > values[1]):
        return Estimate(fallback_probability / 2, fallback_probability, 0.5), True
    return Estimate(*map(float, values)), False


def agent_condition(condition: str) -> str:
    return {"central_info": "raw_history", "typed_pred": "ours", "untyped_pred": "ours_notype_guided"}.get(
        condition, condition)


def run_outcome(solver: Solver, item: Instance, condition: str, outcome: str, llm: LLM | None, *, seed: int,
                track_record: str, controller: Solver | None = None) -> dict:
    ep = Episode.start(solver.setup, outcome)
    ep.central = condition == "central_info"
    agent = None
    if condition in AGENT_CONDITIONS:
        agent = TrackAgent(ep, agent_condition(condition), llm, track_record, seed)
        agent.perceive(ep.prefix)
        while not ep.ended:
            action, _ = agent.act(ep.world)
            start = len(ep.turns)
            ep.act(action)
            for turn in ep.turns[start:] if not ep.ended else ():
                if turn.observation is not None:
                    agent.perceive(turn.observation)
    elif condition == "oracle":
        solver.rollout(ep, (Particle(outcome, 1.0, Episode.start(solver.setup, outcome)),))
    elif condition in FORCED:
        solver.rollout(ep, mode=FORCED[condition])
    else:
        (controller or solver).rollout(ep)
    return {"metrics": score(ep), "invalid_actions": agent.invalid_actions if agent else 0,
            "trace": [{"agent": t.event.agent, "action": str(t.event.action), "success": t.event.success,
                       "decision": t.decision, "travel": t.travel,
                       "observed": t.observation.text if t.observation else None} for t in ep.turns]}


def run_instance(base: BaseScenario, item: Instance, condition: str, llm: LLM | None = None, *, seed: int = 0,
                 track_record: str = "explicit", costs: C.Costs = C.DEFAULT, solver: Solver | None = None) -> dict:
    """Run one condition once under each positive-probability outcome (same instance and seed)."""
    if condition not in (*CONDITIONS, *STUBS):
        raise ValueError(f"unknown condition {condition}")
    if track_record not in ("explicit", "history"):
        raise ValueError(f"unknown track record mode {track_record}")
    needs_llm = condition in AGENT_CONDITIONS or condition in ("typed_pred", "untyped_pred")
    if needs_llm and llm is None:
        raise ValueError(f"{condition} requires an LLM")
    solver = solver or Solver(base, item, costs)
    ref = solver.reference()
    probs = item.outcomes()
    estimate, invalid_estimate, controller = None, False, None
    if condition in PREDICTORS:
        if condition == "true_pred":
            estimate = Estimate.from_instance(item)
        else:  # The initial prompt is identical under every outcome, so one estimate serves all of them.
            ep = Episode.start(solver.setup, next(iter(probs)))
            agent = TrackAgent(ep, agent_condition(condition), llm, track_record, seed)
            agent.perceive(ep.prefix)
            raw = llm.chat_json(agent.messages(ESTIMATE_INSTRUCTION), ESTIMATE_SCHEMA,
                                max_tokens=C.ESTIMATE_TOKENS, tag="decision_estimate")
            estimate, invalid_estimate = read_estimate(raw)
        controller = Solver(base, item, costs, estimate)
    outcomes = {outcome: {"probability": p, **run_outcome(solver, item, condition, outcome, llm, seed=seed,
                                                            track_record=track_record, controller=controller)}
                for outcome, p in probs.items()}
    return {
        "instance": item.id, "base_id": base.id, "pair_id": item.pair_id, "pair_kind": item.pair_kind,
        "act_type": item.act_type, "family": item.family, "reliability": item.reliability,
        "profile": item.profile, "verify_cost": item.verify_cost, "competing_work": item.competing_work,
        "interdependence": item.interdependence, "seed": seed, "condition": condition,
        "model": llm.name if llm else None, "track_record": track_record,
        "key_message": Episode.start(solver.setup, next(iter(probs))).prefix.message[1],
        "estimate": asdict(estimate) if estimate else None, "invalid_estimate": invalid_estimate,
        "reference": asdict(ref), "metrics": expected(outcomes, ref.cost), "outcomes": outcomes,
    }
