"""Deterministic update rules (proposal, Section 2).

* Intentions, predictions and requests update partner records only.
* Completion reports create world beliefs marked `reported`.
* Own observations create `observed` beliefs; they confirm or override reports, and mark
  pending partner commitments as fulfilled or still pending.
* Hedged inferences create a tentative `inferred` belief, only if nothing better is known.
* Corrections retract the speaker's latest record about the object and apply the corrected content.
* Conflicts are not resolved silently: they stay in the log and the summary tells the planner to
  verify or ask before acting on unverified beliefs.
"""

from __future__ import annotations

from ..scenarios.schema import SpeechActRecord
from .store import BeliefState, PartnerRecord, UntypedMessage, WorldBelief

HAND = "your_hand"


def observe(state: BeliefState, step: int, seen: dict[str, list[str] | None],
            tracked: set[str] | None = None) -> None:
    """Integrate an own observation: receptacle -> visible contents (None = closed, nothing learned)."""
    for rec, contents in seen.items():
        if contents is None:
            continue
        for obj in contents:
            prev = state.world.get(obj)
            if prev and prev.status == "reported" and prev.location == rec:
                _resolve_reports(state, obj, rec, confirmed=True, step=step)
            state.world[obj] = WorldBelief(obj, rec, "observed", "self", step,
                                           absent_from=prev.absent_from if prev else {},
                                           last_observed=(rec, step))
            _mark_fulfilled(state, obj, rec, step)
        # Objects we believed (by any means) to be here but are not.
        for obj, b in list(state.world.items()):
            if obj in contents:
                continue
            if b.location == rec or _claimed_at(state, obj, rec) or (tracked and obj in tracked):
                b.absent_from[rec] = step
            if b.location == rec:
                if b.status == "reported":
                    _resolve_reports(state, obj, rec, confirmed=False, step=step)
                    state.log.append(f"[{step}] observation contradicts report: {obj} not at {rec}")
                b.location, b.status, b.source, b.step = None, "observed_absent", "self", step


def hold(state: BeliefState, step: int, obj: str) -> None:
    """Own successful pick: the agent knows the object is in its hand."""
    prev = state.world.get(obj)
    state.world[obj] = WorldBelief(obj, HAND, "observed", "self", step,
                                   absent_from=prev.absent_from if prev else {}, last_observed=(HAND, step))
    _mark_fulfilled(state, obj, HAND, step)


def apply_message(state: BeliefState, rec: SpeechActRecord, speaker: str, step: int, text: str) -> None:
    obj, loc = rec.object, rec.location
    kind = rec.act_type
    if rec.corrects_previous or kind == "correction":
        prior = [r for r in state.records_about(obj, speaker) if r.status in ("active", "pending")] if obj else []
        if prior:
            prior[-1].status = "retracted"
            state.log.append(f"[{step}] {speaker} retracted earlier {prior[-1].kind} about {obj}")
            b = state.world.get(obj)
            if b and b.source == speaker and b.status in ("reported", "inferred", "corrected") \
                    and b.location == prior[-1].location and kind != "correction":
                b.location, b.status, b.step = None, "corrected", step
    if kind == "correction":
        state.partner.append(PartnerRecord("correction", speaker, obj, loc, step, text))
        if obj and loc:
            _set_world(state, obj, loc, "corrected", speaker, step)
        elif obj and obj in state.world and state.world[obj].status in ("reported", "corrected", "inferred"):
            b = state.world[obj]
            b.location, b.status, b.step = None, "corrected", step
        return

    if kind in ("intention", "prediction"):
        state.partner.append(PartnerRecord(kind, speaker, obj, loc, step, text, status="pending"))
        state.log.append(f"[{step}] {speaker} {kind}: {obj} -> {loc} (world state unchanged)")
        return
    if kind == "request":
        state.partner.append(PartnerRecord("request", speaker, obj, loc, step, text, status="pending"))
        state.log.append(f"[{step}] {speaker} requests you put {obj} -> {loc} (world state unchanged)")
        return
    if kind == "report":
        state.partner.append(PartnerRecord("report", speaker, obj, loc, step, text))
        for r in state.records_about(obj, speaker):
            if r.kind in ("intention", "prediction") and r.status == "pending" and r.location == loc:
                r.status = "fulfilled"
        if obj and loc:
            _set_world(state, obj, loc, "reported", speaker, step)
        return
    if kind == "inference":
        state.partner.append(PartnerRecord("inference", speaker, obj, loc, step, text))
        if obj and loc:
            b = state.world.get(obj)
            # A guess never overrides a report/correction; it does supersede an older sighting,
            # but only tentatively.
            if b is None or b.status in ("observed", "observed_absent", "inferred"):
                _set_world(state, obj, loc, "inferred", speaker, step)
        return


def apply_untyped(state: BeliefState, rec: SpeechActRecord, speaker: str, step: int, text: str) -> None:
    """No-type ablation: keep the message, its object/location, time and source; no act label."""
    state.untyped.append(UntypedMessage(speaker, rec.object, rec.location, step, text))


# ---------------------------------------------------------------------------- helpers
def _set_world(state: BeliefState, obj: str, loc: str, status: str, source: str, step: int) -> None:
    prev = state.world.get(obj)
    state.world[obj] = WorldBelief(obj, loc, status, source, step,  # type: ignore[arg-type]
                                   absent_from=prev.absent_from if prev else {},
                                   last_observed=prev.last_observed if prev else None)
    if prev and prev.last_observed and prev.last_observed[0] != loc:
        state.log.append(f"[{step}] {status} belief {obj}@{loc} differs from last sighting "
                         f"{obj}@{prev.last_observed[0]} (step {prev.last_observed[1]})")


def _claimed_at(state: BeliefState, obj: str, rec: str) -> bool:
    return any(r.object == obj and r.location == rec and r.status in ("active", "pending") for r in state.partner)


def _mark_fulfilled(state: BeliefState, obj: str, rec: str, step: int) -> None:
    for r in state.partner:
        if r.object == obj and r.location == rec and r.kind in ("intention", "prediction", "request") \
                and r.status == "pending":
            r.status = "fulfilled"


def _resolve_reports(state: BeliefState, obj: str, rec: str, confirmed: bool, step: int) -> None:
    for r in state.partner:
        if r.object == obj and r.location == rec and r.kind in ("report", "correction", "inference") \
                and r.status == "active":
            r.status = "fulfilled" if confirmed else "contradicted"
