"""Render the belief state as planner context."""

from __future__ import annotations

from .store import BeliefState


def _h(x: str | None) -> str:
    return "?" if x is None else x.replace("_", " ")


_STATUS = {
    "observed": "OBSERVED by you",
    "reported": "believed: Agent {src} REPORTED completing this (you have not seen it yourself)",
    "inferred": "uncertain: only GUESSED by Agent {src}",
    "corrected": "believed: per Agent {src}'s CORRECTION (you have not seen it yourself)",
}


def summarize(state: BeliefState, focus: list[str], v5: bool = False, *, deadline_guidance: bool = False) -> str:
    """v5 (post-hoc, tuned on dev only): pending intentions are stated as commitments the partner is
    expected to carry out, instead of plans that "may never happen" (v4 made planners answer "unknown"
    to "will A do X?" after A said it would)."""
    lines = ["Belief state (your current best estimate of the world; partner plans are listed separately "
             "and are NOT facts):", "Object locations:"]
    for obj in focus:
        b = state.world.get(obj)
        if b is None:
            lines.append(f"- {_h(obj)}: unknown")
            continue
        if b.status == "observed_absent":
            where = ", ".join(_h(r) for r in b.absent_from) or "its last known location"
            lines.append(f"- {_h(obj)}: location unknown; you OBSERVED it is NOT on/in the {where} (step {b.step})")
            continue
        if b.location is None:
            line = f"- {_h(obj)}: location unknown (Agent {b.source}'s earlier claim was retracted at step {b.step})"
            if b.last_observed:
                line += f"; you last saw it at the {_h(b.last_observed[0])} (step {b.last_observed[1]})"
            lines.append(line)
            continue
        if b.location == "your_hand":
            lines.append(f"- {_h(obj)}: in YOUR HAND (you picked it up at step {b.step}; place it to finish)")
            continue
        status = _STATUS[b.status].format(src=b.source)
        line = f"- {_h(obj)}: at the {_h(b.location)}, {status} (step {b.step})"
        if b.status != "observed" and b.last_observed:
            line += f"; you last saw it at the {_h(b.last_observed[0])} (step {b.last_observed[1]})"
        lines.append(line)

    pending = [r for r in state.partner if r.kind in ("intention", "prediction") and r.status == "pending"]
    requests = [r for r in state.partner if r.kind == "request" and r.status == "pending"]
    retracted = [r for r in state.partner if r.status == "retracted"]
    contradicted = [r for r in state.partner if r.status == "contradicted"]
    lines.append("Partner commitments NOT yet reported done (these are plans, not facts):")
    if v5:
        lines += [(f"- Agent {r.speaker} has committed to put the {_h(r.object)} at the {_h(r.location)} themselves "
                   f"(said at step {r.step}; expected, but NOT done yet)") if r.kind == "intention" else
                  (f"- Agent {r.speaker} predicts the {_h(r.object)} will be at the {_h(r.location)} "
                   f"(said at step {r.step}; a forecast, not a commitment)") for r in pending] or ["- none"]
        if pending and not deadline_guidance:
            lines.append("  (Expect a partner to carry out its commitments, but nothing is done until it is reported "
                         "or you observe it. Do not wait idly: if a commitment is still pending once your own work is "
                         "done, ask Agent A about it or do it yourself.)")
    else:
        lines += [f"- Agent {r.speaker} {'intends' if r.kind == 'intention' else 'predicts'} the {_h(r.object)} "
                  f"will be at the {_h(r.location)} (said at step {r.step})" for r in pending] or ["- none"]
        if pending and not deadline_guidance:
            lines.append("  (A pending commitment may be delayed or never happen. Do not wait idly for it: if it is "
                         "still pending once your own work is done, ask Agent A about it or do it yourself.)")
    lines.append("Requests addressed to you (not done by anyone yet):")
    lines += [f"- Agent {r.speaker} asked you to put the {_h(r.object)} at the {_h(r.location)} (step {r.step})"
              for r in requests] or ["- none"]
    if retracted or contradicted:
        lines.append("Statements that are no longer valid:")
        lines += [f"- Agent {r.speaker}'s earlier {r.kind} about the {_h(r.object)} was RETRACTED" for r in retracted]
        lines += [f"- Agent {r.speaker}'s {r.kind} that the {_h(r.object)} is at the {_h(r.location)} was "
                  f"CONTRADICTED by your observation" for r in contradicted]
    unverified = [o for o in focus if (b := state.world.get(o)) and b.status in ("reported", "inferred", "corrected")]
    if unverified and not deadline_guidance:
        lines.append("Not confirmed by your own observation (worth checking before you declare the task complete): "
                     + ", ".join(_h(o) for o in unverified))
    if deadline_guidance:
        lines.append(DEADLINE_GUIDANCE)
    return "\n".join(lines)


def summarize_untyped(state: BeliefState, focus: list[str], guidance: bool = False, *,
                      deadline_guidance: bool = False) -> str:
    """No-type ablation: same object-keyed structure, time and source fields, no act labels."""
    lines = ["Memory (organized by object; each entry has time and source):", "Object locations you observed:"]
    for obj in focus:
        b = state.world.get(obj)
        if b is None:
            lines.append(f"- {_h(obj)}: never observed")
        elif b.status == "observed_absent":
            where = ", ".join(_h(r) for r in b.absent_from)
            lines.append(f"- {_h(obj)}: observed NOT on/in the {where} (step {b.step})")
        elif b.location == "your_hand":
            lines.append(f"- {_h(obj)}: in YOUR HAND (step {b.step})")
        else:
            lines.append(f"- {_h(obj)}: observed at the {_h(b.location)} (step {b.step})")
    lines.append("Partner statements, by object:")
    any_msg = False
    for obj in focus:
        msgs = [m for m in state.untyped if m.object == obj]
        for m in msgs:
            any_msg = True
            lines.append(f"- [{_h(obj)}] step {m.step}, source Agent {m.speaker}, about the {_h(m.location)}: "
                         f"\"{m.text}\"")
    if not any_msg:
        lines.append("- none")
    if guidance:
        lines.append(DEADLINE_GUIDANCE if deadline_guidance else GUIDANCE_NO_TYPES)
    return "\n".join(lines)


# Guidance-matched ablation: the same behavioural advice the typed summary gives (plans are not facts,
# do not wait idly for a pending commitment, check before declaring done), stated without act labels,
# so the typed condition differs from it only in the speech-act typing itself.
GUIDANCE_NO_TYPES = (
    "Guidance: a partner's statement may describe something already done, something it plans or predicts, "
    "something it asks you to do, a guess, or a correction; a plan or prediction is NOT a fact. A planned "
    "action may be delayed or never happen: do not wait idly for it; if it is still pending once your own work "
    "is done, ask Agent A about it or do it yourself. Anything you have not observed yourself is worth checking "
    "before you declare the task complete.")

DEADLINE_GUIDANCE = (
    "Guidance: plans and predictions do not establish that a transfer has happened. Use available evidence, "
    "work remaining, and rounds left to decide whether to rely, verify, ask, wait, or take over.")
