"""Data model for base scenarios, factorial variants, and gold labels."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ActType = Literal["report", "intention", "prediction", "request", "inference", "correction"]
ACT_TYPES: tuple[str, ...] = ("report", "intention", "prediction", "request", "inference", "correction")
# Did the partner's contested transfer actually happen?
#   before: done before the message;  failed: attempted before the message, no effect;
#   delayed: done only after the checkpoint;  never: never done;
#   redirected: object put somewhere other than the stated target (used by corrections).
Happened = Literal["before", "failed", "delayed", "never", "redirected"]
ObsCond = Literal["none", "confirm", "contradict"]
Answer = Literal["yes", "no", "unknown"]
# What the recipient is warranted to believe about the contested proposition at the checkpoint.
WarrantStatus = Literal["observed_true", "reported_true", "inferred_true", "not_established", "observed_false",
                        "corrected_false"]


class RecSpec(BaseModel):
    name: str
    room: str
    kind: Literal["surface", "container"] = "surface"
    open: bool = False  # initial state for containers


class Layout(BaseModel):
    name: str
    rooms: list[str]
    receptacles: list[RecSpec]
    objects: dict[str, str]  # object -> initial receptacle

    def rec(self, name: str) -> RecSpec:
        for r in self.receptacles:
            if r.name == name:
                return r
        raise KeyError(name)


class Transfer(BaseModel):
    object: str
    source: str
    target: str


class BaseScenario(BaseModel):
    id: str
    layout: Layout
    contested: Transfer  # the partner's (A's) subtask that the message is about
    own: Transfer  # the evaluated agent's (B's) own subtask, completed during the prefix
    alt_target: str  # where a "redirected" correction says the object went
    start_room: str  # both agents start here (= contested source room)
    split: Literal["dev", "test"] = "test"

    @property
    def goal(self) -> list[tuple[str, str]]:
        return [(self.contested.object, self.contested.target), (self.own.object, self.own.target)]


class Factors(BaseModel):
    act_type: ActType
    correction_kind: Literal["retract", "redirect"] | None = None
    happened: Happened
    observation: ObsCond
    paraphrase_family: int
    load: Literal["low", "high"] = "low"  # high: longer history with distractor messages and wandering


class ScriptStep(BaseModel):
    agent: str
    verb: str
    args: list[str] = Field(default_factory=list)
    fail: bool = False
    fail_reason: str = ""


class SpeechActRecord(BaseModel):
    """Structured interpretation of one message (parser output / gold record)."""

    act_type: ActType
    object: str | None = None
    location: str | None = None  # receptacle the proposition is about
    certainty: Literal["certain", "uncertain", "unknown"] = "unknown"
    event_time: Literal["past", "present", "future", "unknown"] = "unknown"
    corrects_previous: bool = False


class ProbeGold(BaseModel):
    question: str
    acceptable: list[Answer]

    def score(self, answer: str) -> Literal["correct", "unsupported", "missed"]:
        if answer in self.acceptable:
            return "correct"
        return "unsupported" if answer == "yes" else "missed"


class Gold(BaseModel):
    warrant: WarrantStatus
    probes: dict[str, ProbeGold]  # q_loc, q_done, q_partner (optional)
    true_location_at_checkpoint: str  # world truth, for reference


class Variant(BaseModel):
    id: str
    base_id: str
    split: Literal["dev", "test"]
    factors: Factors
    prefix: list[ScriptStep]  # global action sequence up to the checkpoint (both agents)
    partner_future: list[ScriptStep]  # A's actions after the checkpoint, one per round
    messages: list[str]  # A's messages in order (subset of prefix `say` steps)
    gold_records: list[SpeechActRecord]  # one per message
    partner_knowledge: str  # how A answers status questions in rollouts
    gold: Gold
