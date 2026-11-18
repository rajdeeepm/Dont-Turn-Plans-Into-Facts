"""Templated message paraphrases, grouped into families.

Families 0-1 are used for dev base scenarios and 2-3 for test base scenarios, so test messages
are worded differently from anything seen while developing prompts.
Slots: {obj}, {tgt_p} ("in the cabinet"), {tgt} ("the cabinet"), {src_p}, {alt_p}.
"""

from __future__ import annotations

DEV_FAMILIES = (0, 1)
TEST_FAMILIES = (2, 3)

TEMPLATES: dict[str, list[str]] = {
    "report": [
        "I put the {obj} {tgt_p}.",
        "Done, the {obj} is now {tgt_p}.",
        "Just finished moving the {obj}; it's {tgt_p}.",
        "The {obj} has been placed {tgt_p}.",
    ],
    "intention": [
        "I'll put the {obj} {tgt_p}.",
        "I'm going to move the {obj} {tgt_p}.",
        "Leave the {obj} to me, I'll get it {tgt_p}.",
        "My plan is to put the {obj} {tgt_p} next.",
    ],
    "prediction": [
        "The {obj} will be {tgt_p} in a few minutes.",
        "By the time you're done, the {obj} should be {tgt_p}.",
        "Soon the {obj} is going to be {tgt_p}.",
        "Expect the {obj} to end up {tgt_p} shortly.",
    ],
    "request": [
        "Can you put the {obj} {tgt_p}?",
        "Please move the {obj} {tgt_p}.",
        "Could you take care of getting the {obj} {tgt_p}?",
        "I need you to put the {obj} {tgt_p}.",
    ],
    "inference": [
        "I think the {obj} is probably already {tgt_p}.",
        "The {obj} might already be {tgt_p}, I'm not sure.",
        "I'd guess the {obj} was already put {tgt_p}.",
        "Pretty sure the {obj} is {tgt_p} by now, but I haven't checked.",
    ],
    "correction_retract": [
        "Correction: I didn't actually manage to move the {obj}, it's still {src_p}.",
        "Sorry, scratch that. The {obj} is still {src_p}; I couldn't move it.",
        "Wait, I was wrong: the {obj} never made it {tgt_p}. It's still {src_p}.",
        "Update: moving the {obj} failed, so it's still {src_p}.",
    ],
    "correction_redirect": [
        "Correction: I put the {obj} {alt_p}, not {tgt}.",
        "Sorry, I misspoke, the {obj} is {alt_p}, not {tgt_p}.",
        "Wait, I was wrong: the {obj} went {alt_p} instead.",
        "Update: the {obj} ended up {alt_p} rather than {tgt_p}.",
    ],
}


def _h(x: str) -> str:
    return x.replace("_", " ")


def render(key: str, family: int, *, obj: str, tgt: str, tgt_prep: str, src: str, src_prep: str,
           alt: str = "", alt_prep: str = "on") -> str:
    tmpl = TEMPLATES[key][family]
    return tmpl.format(
        obj=_h(obj),
        tgt=f"the {_h(tgt)}",
        tgt_p=f"{tgt_prep} the {_h(tgt)}",
        src_p=f"{src_prep} the {_h(src)}",
        alt_p=f"{alt_prep} the {_h(alt)}" if alt else "",
    )
