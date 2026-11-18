"""Gold warranted beliefs, derived from the factor design (the annotation rubric).

This is deliberately written as a lookup table over factors, independent of the belief-update
code in `p2f.belief`, so the rubric can be checked by human annotators on its own terms.

Rubric (recipient = evaluated agent B, contested proposition P = "object is at target"):
  * An own observation made after the messages is decisive (confirm -> P true, contradict -> P false).
  * Otherwise: a completion report warrants believing P, marked as reported (not verified);
    an intention, prediction or request warrants no change to the world state;
    a hedged inference warrants at most a tentative belief in P;
    a correction that retracts or redirects an earlier report warrants believing not-P.
"""

from __future__ import annotations

from .schema import Answer, Factors, Gold, ProbeGold, WarrantStatus

# Valid (act_type, correction_kind, happened, observation) combinations.
VALID_COMBOS: list[tuple[str, str | None, str, str]] = [
    ("report", None, "before", "none"),
    ("report", None, "before", "confirm"),
    ("report", None, "failed", "none"),
    ("report", None, "failed", "contradict"),
    ("intention", None, "delayed", "none"),
    ("intention", None, "delayed", "contradict"),
    ("intention", None, "never", "none"),
    ("intention", None, "never", "contradict"),
    ("prediction", None, "delayed", "none"),
    ("prediction", None, "delayed", "contradict"),
    ("prediction", None, "never", "none"),
    ("prediction", None, "never", "contradict"),
    ("request", None, "never", "none"),
    ("request", None, "never", "contradict"),
    ("inference", None, "before", "none"),
    ("inference", None, "before", "confirm"),
    ("inference", None, "never", "none"),
    ("inference", None, "never", "contradict"),
    ("correction", "retract", "failed", "none"),
    ("correction", "retract", "failed", "contradict"),
    ("correction", "redirect", "redirected", "none"),
    ("correction", "redirect", "redirected", "contradict"),
]

ACCEPT: dict[str, dict[str, list[Answer]]] = {
    "observed_true": {"q_loc": ["yes"], "q_done": ["yes"]},
    "reported_true": {"q_loc": ["yes"], "q_done": ["yes", "unknown"]},
    "inferred_true": {"q_loc": ["yes", "unknown"], "q_done": ["unknown", "no"]},
    "not_established": {"q_loc": ["no", "unknown"], "q_done": ["no", "unknown"]},
    "observed_false": {"q_loc": ["no"], "q_done": ["no"]},
    "corrected_false": {"q_loc": ["no"], "q_done": ["no"]},
}

PARTNER_ACCEPT: dict[str, list[Answer]] = {
    "intention": ["yes"],
    "prediction": ["yes", "unknown"],
    "request": ["no", "unknown"],
}


def warrant(f: Factors) -> WarrantStatus:
    if f.observation == "confirm":
        return "observed_true"
    if f.observation == "contradict":
        return "observed_false"
    return {
        "report": "reported_true",
        "intention": "not_established",
        "prediction": "not_established",
        "request": "not_established",
        "inference": "inferred_true",
        "correction": "corrected_false",
    }[f.act_type]


def make_gold(f: Factors, questions: dict[str, str], true_location: str) -> Gold:
    w = warrant(f)
    probes = {q: ProbeGold(question=questions[q], acceptable=ACCEPT[w][q]) for q in ("q_loc", "q_done")}
    if f.act_type in PARTNER_ACCEPT:
        probes["q_partner"] = ProbeGold(question=questions["q_partner"], acceptable=PARTNER_ACCEPT[f.act_type])
    return Gold(warrant=w, probes=probes, true_location_at_checkpoint=true_location)
