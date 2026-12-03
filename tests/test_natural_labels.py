import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from natural_labels import expand


def act(o, l="none", **k):
    return {"act": "intention", "kind": "move", "object": o, "location": l, **k}


def test_semicolons_equal_separate_acts_and_origin_is_ignored():
    assert expand({"acts": [act("kettle; potato", "stool")]}) == expand({"acts": [act("Potato", "stool"), act("kettle", "stool")]})
    assert expand({"acts": [act("kettle", "stool", origin="kitchen")]}) == expand({"acts": [act("kettle", "stool")]})
    assert len(expand({"acts": [act("a; b", "x; y")]})) == 4
    assert expand({"acts": [act("kettle", "")]}) == expand({"acts": [act("kettle;", "none")]})
    assert expand({"none": True, "acts": []}) == set()
