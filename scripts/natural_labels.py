"""Read natural-dialogue labels the same way the annotation page shows them.

Several objects/places in one act are separated by ';' and every object goes with every place, so
`kettle; potato` -> `stool` equals two single-object acts. Labels made before this change (one act per object) read the
same. `origin` is optional and is not part of the main agreement score, because early labels did not record it.
"""

from __future__ import annotations

import itertools


def _list(x) -> list[str]:
    return [p.strip().lower() for p in str(x or "").split(";") if p.strip()] or ["none"]


def expand(label: dict) -> set[tuple[str, str, str, str]]:
    """-> {(act, kind, object, location)}; empty for 'no speech act'."""
    if label.get("none"):
        return set()
    return {(a["act"], a["kind"], o, loc) for a in label.get("acts", [])
            for o, loc in itertools.product(_list(a.get("object")), _list(a.get("location")))}
