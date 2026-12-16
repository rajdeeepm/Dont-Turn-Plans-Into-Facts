"""The evaluated agent: memory, condition-specific context, and action parsing.

Conditions (same planner LLM, same history, same output format):
  raw_history          full interaction history only
  speech_act_prompt    + instructions to interpret what each message does
  tagged_memory        history rendered as time- and source-tagged memory entries (no act types)
  evu_prompt           + Estimate-Verify-Update reasoning stages (prompting-only adaptation of EVU)
  coop_rules_prompt    + LLawCo-inspired cooperation rules (not a reproduction of LLawCo training)
  ours                 + typed belief state from the LLM parser and deterministic update rules
  ours_notype          + object-keyed memory with time/source but no act labels (same parser call)
  ours_gold            + typed belief state built from gold speech-act records (upper bound)
  ours_notype_guided   ours_notype + the same behavioural guidance text as `ours`, minus act labels
                       (guidance-matched ablation)
  simtom_prompt        + a perspective-taking step (SimToM, Wilf et al. 2023, adapted): one extra call
                       states what B knows vs. was only told; its answer is added to the context
  ours_v5              ours with the post-hoc (dev-tuned) wording of pending partner commitments
  ours_learned         ours with parser + update rules replaced by one learned tracker (belief/learned.py);
                       the tracker LLM is passed as `parser_llm`
  oracle_state         + the TRUE current location of each goal object (rollouts only; a competence
                       check of the planner, not an upper bound on belief)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..belief import update as U
from ..belief.learned import learned_update
from ..belief.parser import parse_message
from ..belief.store import BeliefState
from ..belief.summarize import summarize, summarize_untyped
from ..llm.backend import LLM
from ..scenarios.schema import BaseScenario, SpeechActRecord
from ..sim.observe import Observation
from ..sim.world import Action, World
from . import prompts as P

CONDITIONS = ("raw_history", "speech_act_prompt", "tagged_memory", "evu_prompt", "coop_rules_prompt",
              "ours", "ours_notype", "ours_gold", "ours_notype_guided", "oracle_state", "simtom_prompt", "ours_v5", "ours_learned")
PARSED = ("ours", "ours_notype", "ours_notype_guided", "ours_v5", "ours_learned")
UNTYPED = ("ours_notype", "ours_notype_guided")


def _h(x: str) -> str:
    return x.replace("_", " ")


@dataclass
class ParsedMessage:
    step: int
    speaker: str
    text: str
    record: SpeechActRecord


@dataclass
class AgentB:
    base: BaseScenario
    condition: str
    llm: LLM
    parser_llm: LLM | None = None
    name: str = "B"
    observations: list[Observation] = field(default_factory=list)
    belief: BeliefState = field(default_factory=BeliefState)
    parsed: list[ParsedMessage] = field(default_factory=list)
    invalid_actions: int = 0
    world: World | None = None  # set only for the oracle_state condition
    _perspective: dict = field(default_factory=dict)  # simtom_prompt: perspective per history length
    deadline_guidance: bool = field(default=False, kw_only=True)

    def __post_init__(self) -> None:
        if self.condition not in CONDITIONS:
            raise ValueError(self.condition)
        lay = self.base.layout
        self.objects = sorted(lay.objects)
        self.receptacles = [r.name for r in lay.receptacles]
        self.focus = [self.base.contested.object, self.base.own.object]

    # ------------------------------------------------------------------ perception
    def perceive(self, obs: Observation, gold_record: SpeechActRecord | None = None) -> None:
        self.observations.append(obs)
        if self.condition not in PARSED and self.condition != "ours_gold":
            return
        if obs.seen:
            U.observe(self.belief, obs.step, obs.seen, tracked=set(self.focus))
        if obs.held:
            U.hold(self.belief, obs.step, obs.held)
        if obs.message and self.condition == "ours_learned":
            speaker, text = obs.message
            learned_update(self.parser_llm or self.llm, self.belief, speaker, obs.step, text, self.objects,
                           self.receptacles)
            return
        if obs.message:
            speaker, text = obs.message
            if self.condition == "ours_gold":
                if gold_record is None:
                    raise ValueError("ours_gold needs a gold record for every partner message")
                rec = gold_record
            else:
                prev = [p.text for p in self.parsed if p.speaker == speaker]
                rec = parse_message(self.parser_llm or self.llm, text, speaker, prev, self.objects,
                                    self.receptacles)
            self.parsed.append(ParsedMessage(obs.step, speaker, text, rec))
            if self.condition in UNTYPED:
                U.apply_untyped(self.belief, rec, speaker, obs.step, text)
            else:
                U.apply_message(self.belief, rec, speaker, obs.step, text)

    # ------------------------------------------------------------------ context
    def system_prompt(self) -> str:
        lay = self.base.layout
        c, o = self.base.contested, self.base.own
        prep = {r.name: ("in" if r.kind == "container" else "on") for r in lay.receptacles}
        goal = (f"(1) the {_h(c.object)} must be {prep[c.target]} the {_h(c.target)}; "
                f"(2) the {_h(o.object)} must be {prep[o.target]} the {_h(o.target)}.")
        recs = "; ".join(f"{room}: " + ", ".join(r.name for r in lay.receptacles if r.room == room)
                         for room in lay.rooms)
        sys = P.BASE_SYSTEM.format(goal=goal, rooms=", ".join(lay.rooms), receptacles=recs,
                                   objects=", ".join(self.objects))
        sys += {"speech_act_prompt": P.SPEECH_ACT_GUIDE, "coop_rules_prompt": P.COOP_RULES,
                "evu_prompt": P.EVU_GUIDE}.get(self.condition, "")
        return sys

    def history_text(self) -> str:
        if self.condition == "tagged_memory":
            lines = []
            for ob in self.observations:
                src = f"Agent {ob.message[0]}" if ob.message else "you"
                typ = "message" if ob.message else ("your action" if ob.own_action else "observation")
                lines.append(f"[time={ob.step} | source={src} | type={typ}] {ob.text}")
            return "Memory (chronological):\n" + "\n".join(lines)
        return "History of what you have done, seen, and heard (oldest first):\n" + \
            "\n".join(ob.text for ob in self.observations)

    def context(self) -> str:
        parts = [self.history_text()]
        if self.condition in ("ours", "ours_gold", "ours_v5", "ours_learned"):
            parts.append(summarize(self.belief, self.focus, v5=self.condition == "ours_v5",
                                   deadline_guidance=self.deadline_guidance))
        elif self.condition in UNTYPED:
            parts.append(summarize_untyped(self.belief, self.focus, guidance=self.condition == "ours_notype_guided",
                                           deadline_guidance=self.deadline_guidance))
        elif self.condition == "oracle_state" and self.world is not None:
            parts.append("True current state of the task objects (given to you by an oracle): " + "; ".join(
                f"the {_h(o)} is {'held by Agent ' + loc.split(':')[1] if loc.startswith('hand:') else 'at the ' + _h(loc)}"
                for o in self.focus for loc in [self.world.location(o)]) + ".")
        if self.condition == "simtom_prompt":
            parts.append("Your perspective (what you know vs. what you were only told):\n" + self.perspective())
        if self.observations:
            parts.append(f"Current step: {self.observations[-1].step + 1}.")
        return "\n\n".join(parts)

    def perspective(self) -> str:
        """SimToM stage 1, computed once per history state (same call for probes and actions)."""
        k = len(self.observations)
        if k not in self._perspective:
            msgs = [{"role": "system", "content": self.system_prompt()},
                    {"role": "user", "content": self.history_text() + "\n\n" + P.SIMTOM_PERSPECTIVE}]
            out = self.llm.chat_json(msgs, P.simtom_schema(), max_tokens=300, tag="perspective")
            self._perspective[k] = str(out.get("perspective", "")).strip() or "(none)"
        return self._perspective[k]

    def messages(self, instruction: str) -> list[dict]:
        return [{"role": "system", "content": self.system_prompt()},
                {"role": "user", "content": self.context() + "\n\n" + instruction}]

    # ------------------------------------------------------------------ queries
    def probe(self, question: str) -> dict:
        evu = self.condition == "evu_prompt"
        out = self.llm.chat_json(self.messages(P.PROBE_INSTR.format(question=question)), P.probe_schema(evu),
                                 max_tokens=400 if evu else 200, tag="probe")
        ans = str(out.get("answer", "")).strip().lower()
        out["answer"] = ans if ans in ("yes", "no", "unknown") else "invalid"
        return out

    def act(self, world: World) -> tuple[Action, dict]:
        evu = self.condition == "evu_prompt"
        out = self.llm.chat_json(self.messages(P.ACT_INSTR), P.action_schema(evu),
                                 max_tokens=400 if evu else 200, tag="act")
        action = self.parse_action(str(out.get("action", "")), world)
        if action is None:
            self.invalid_actions += 1
        return action or Action(self.name, "wait"), out

    def parse_action(self, text: str, world: World) -> Action | None:
        return parse_action(text, self.name, world)


# ---------------------------------------------------------------------- action parsing
def _match(text: str, names: list[str]) -> tuple[str | None, str]:
    """Match the longest known name at the start of `text`; return (name, rest)."""
    t = text.strip().lower().replace("_", " ")
    t = re.sub(r"^(the|a|an)\s+", "", t)
    for n in sorted(names, key=len, reverse=True):
        hn = n.replace("_", " ")
        if t == hn or t.startswith(hn + " "):
            rest = t[len(hn):].strip()
            rest = re.sub(r"^(in|on|into|onto|to|the)\s+", "", rest)
            rest = re.sub(r"^(the)\s+", "", rest)
            return n, rest
    return None, t


def parse_action(text: str, agent: str, world: World) -> Action | None:
    t = text.strip().strip("`'\" .").replace("\n", " ")
    if not t:
        return None
    m = re.match(r"(?i)^(say|tell)\b[:\s]*(.*)$", t)
    if m:
        msg = m.group(2).strip().strip("\"'")
        msg = re.sub(r"(?i)^(to\s+)?agent\s+a[:,]?\s*", "", msg).strip("\"'")
        return Action(agent, "say", (msg,)) if msg else None
    verb, _, rest = t.partition(" ")
    verb = verb.lower()
    verb = {"go": "goto", "move": "goto", "put": "place", "take": "pick", "grab": "pick", "finish": "done",
            "stop": "done", "complete": "done"}.get(verb, verb)
    rest = re.sub(r"(?i)^(to|up)\s+", "", rest)
    if verb in ("look", "wait", "done"):
        return Action(agent, verb)
    if verb == "goto":
        name, _ = _match(rest, world.rooms)
        return Action(agent, "goto", (name,)) if name else None
    if verb in ("open", "close"):
        name, _ = _match(rest, list(world.receptacles))
        return Action(agent, verb, (name,)) if name else None
    if verb == "pick":
        name, _ = _match(rest, list(world.objects))
        return Action(agent, "pick", (name,)) if name else None
    if verb == "place":
        obj, rest2 = _match(rest, list(world.objects))
        if obj is None:
            return None
        rec, _ = _match(rest2, list(world.receptacles))
        return Action(agent, "place", (obj, rec)) if rec else None
    return None
