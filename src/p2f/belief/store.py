"""Typed belief memory for the evaluated agent.

World beliefs and partner records are kept separate: what the partner *says* it will do,
predicts, asks for, or guesses never becomes a world belief by itself. Only completion
reports (marked `reported`), corrections, hedged inferences (marked `inferred`) and the
agent's own observations (marked `observed`) touch the world-state estimate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

WorldStatus = Literal["observed", "reported", "inferred", "corrected", "observed_absent"]
RecordKind = Literal["intention", "prediction", "request", "report", "inference", "correction"]
RecordStatus = Literal["pending", "fulfilled", "contradicted", "retracted", "active"]


@dataclass
class WorldBelief:
    object: str
    location: str | None  # believed receptacle; None = unknown (e.g. observed absent from last location)
    status: WorldStatus
    source: str  # "self" or partner id
    step: int
    absent_from: dict[str, int] = field(default_factory=dict)  # receptacle -> step observed absent
    last_observed: tuple[str, int] | None = None  # (receptacle, step) of the latest own sighting


@dataclass
class PartnerRecord:
    kind: RecordKind
    speaker: str
    object: str | None
    location: str | None
    step: int
    text: str
    status: RecordStatus = "active"


@dataclass
class UntypedMessage:
    """Used by the no-type ablation: message stored per object with time and source only."""

    speaker: str
    object: str | None
    location: str | None
    step: int
    text: str


@dataclass
class BeliefState:
    world: dict[str, WorldBelief] = field(default_factory=dict)
    partner: list[PartnerRecord] = field(default_factory=list)
    untyped: list[UntypedMessage] = field(default_factory=list)
    log: list[str] = field(default_factory=list)  # human-readable update trace (for error analysis)

    def records_about(self, obj: str, speaker: str | None = None) -> list[PartnerRecord]:
        return [r for r in self.partner if r.object == obj and (speaker is None or r.speaker == speaker)]
