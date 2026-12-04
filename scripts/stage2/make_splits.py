"""Roadmap splits for PARTNR-Dialog (Dec 4, 2026), built from LLawCo's `val` (1,000 episodes, 12 scenes); runs on the DL box.

    p2f_test.json.gz  untouched final test: every `val` episode in a scene that is not in `val_mini` (6 scenes)
    p2f_dev.json.gz   development: `val` episodes in `val_mini` scenes that are not themselves in `val_mini`
`val_mini` (0-149 old test, 150-249 dev, 250-349 Dec 3 test, 350-368 bug check) stays as it was. An episode counts as
"in val_mini" if its instruction and scene match (whatever its episode_id). Writes the two files next to `val.json.gz` and a list
of (episode_id, scene_id, position) to data/partnr_splits.json; it never prints or stores instructions.

    python3 make_splits.py <llawco dataset dir> <repo>/data/partnr_splits.json
"""
import gzip
import hashlib
import json
import sys
from pathlib import Path

d, out = Path(sys.argv[1]), Path(sys.argv[2])
val = json.load(gzip.open(d / "val.json.gz"))
mini = json.load(gzip.open(d / "val_mini.json.gz"))["episodes"]
key = lambda e: (e["instruction"], e["scene_id"])  # noqa: E731  (not episode_id: a renumbered copy must not leak)
mk, ms = {key(e) for e in mini}, {e["scene_id"] for e in mini}
test = [e for e in val["episodes"] if e["scene_id"] not in ms]
dev = [e for e in val["episodes"] if e["scene_id"] in ms and key(e) not in mk]
assert len({key(e) for e in test} & mk) == 0 and not ({e["instruction"] for e in test} & {e["instruction"] for e in mini})
res = {"source": "LLawCo data/datasets/partnr_episodes/v0_0/val.json.gz",
       "val_sha256": hashlib.sha256((d / "val.json.gz").read_bytes()).hexdigest(), "splits": {}}
for name, eps in (("p2f_test", test), ("p2f_dev", dev)):
    f = d / f"{name}.json.gz"
    with open(f, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as g:  # mtime=0: same bytes every time
        g.write(json.dumps({**{k: v for k, v in val.items() if k != "episodes"}, "episodes": eps}).encode())
    res["splits"][name] = {"file": f.name, "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "n": len(eps),
                           "scenes": sorted({e["scene_id"] for e in eps}),
                           "episodes": [[i, str(e["episode_id"]), e["scene_id"]] for i, e in enumerate(eps)]}
    print(name, len(eps), "episodes,", len({e["scene_id"] for e in eps}), "scenes")
out.write_text(json.dumps(res, indent=1))
