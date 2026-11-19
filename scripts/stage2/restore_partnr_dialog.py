"""Restore PARTNR-Dialog's environment package in a LLawCo checkout (idempotent).

The public LLawCo release omits `habitat_llm/agent/env` (its .gitignore drops every `env/` directory).
Everything LLawCo imports from it (EnvironmentInterface, register_sensors/actions/measures, the
Collaboration dataset classes, the evaluation helpers) exists in upstream PARTNR (`partnr-planner`),
which LLawCo forks. Upstream has no speech channel, so we add the one LLawCo's planners expect:

  * `TalkSkill` emits {"source": "agent_k", "content": text, "type": "speech"} as the agent's
    low-level action. `EnvironmentInterface.step` now pulls these out, replaces them with a no-op
    motion (zeros), steps physics, and queues the speech.
  * `parse_observations` then delivers the queued speech to every agent as
    `observations["events"]`: one int tensor per utterance holding the code points of
    "agent_k<|SEP|>text" -- the format `roco_planner_comm.parse_speech` decodes. Each utterance is
    delivered once; planners skip their own.

    python scripts/stage2/restore_partnr_dialog.py <partnr-planner> <LLawCo_partnr>
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

MARK = "# >>> p2f patch"

STEP_OLD = """        # get the joint final_action_vector
        final_action_vector = self.get_final_action_vector(low_level_actions)
"""
STEP_NEW = f"""        {MARK}: PARTNR-Dialog speech channel -- speech actions become no-op motions + queued events
        _speech, _motion = [], {{}}
        for _uid, _a in low_level_actions.items():
            if isinstance(_a, dict) and _a.get("type") == "speech":
                _speech.append(f"{{_a['source']}}<|SEP|>{{_a['content']}}")
            else:
                _motion[_uid] = _a
                self._p2f_action_shape = getattr(_a, "shape", None)
        if not _motion:
            _shape = getattr(self, "_p2f_action_shape", None) or self.env.action_space.shape
            _motion = {{"noop": np.zeros(_shape, dtype=np.float32)}}
        self._p2f_events = getattr(self, "_p2f_events", []) + _speech
        low_level_actions = _motion

        # get the joint final_action_vector
        final_action_vector = self.get_final_action_vector(low_level_actions)
"""
PARSE_OLD = """    def parse_observations(self, obs):
        return self.__parse_observations(obs)
"""
PARSE_NEW = f"""    def parse_observations(self, obs):
        batch = self.__parse_observations(obs)
        {MARK}: deliver queued speech once, in the encoding roco_planner_comm.parse_speech decodes
        events = getattr(self, "_p2f_events", [])
        if events:
            # one row per utterance, padded with -1 (parse_speech drops negative codes); a padded
            # 2-D tensor because the observation batch is a TensorDict
            _codes = [[ord(c) for c in e] for e in events]
            _ev = torch.full((len(_codes), max(map(len, _codes))), -1, dtype=torch.int64)
            for _i, _c in enumerate(_codes):
                _ev[_i, : len(_c)] = torch.tensor(_c, dtype=torch.int64)
            batch["events"] = _ev
            self._p2f_events = []
        return batch
"""


DEVICE_OLD = '        if conf.device == "cpu":\n'
DEVICE_NEW = '        if conf.device == "cpu" or not torch.cuda.is_available():  # p2f: CPU-only torch on sm_120 hosts\n'


def fix_planner_init(llawco: str) -> None:
    """The release's planner/__init__.py is alphabetically sorted, so submodules that import a base
    class from `habitat_llm.planner` run before it is bound (circular import). Put the base classes
    first, in dependency order, as upstream PARTNR does."""
    p = Path(llawco) / "habitat_llm/planner/__init__.py"
    lines = p.read_text().splitlines(keepends=True)
    imports = [l for l in lines if l.startswith("from habitat_llm.planner.")]
    bases = ["planner", "llm_planner", "zero_shot_react_planner"]
    def rank(l: str) -> int:
        mod = l.split()[1].rsplit(".", 1)[1]
        return bases.index(mod) if mod in bases else len(bases)
    # the release's zero_shot_react_planner_comm.py names its class ZeroShotReactPlanner, while the
    # configs target habitat_llm.planner.ZeroShotReactPlannerComm
    bad = ("from habitat_llm.planner.zero_shot_react_planner_comm import ZeroShotReactPlannerComm")
    imports = [l.replace(bad, "from habitat_llm.planner.zero_shot_react_planner_comm import "
                              "ZeroShotReactPlanner as ZeroShotReactPlannerComm") for l in imports]
    lines = [l.replace(bad, "from habitat_llm.planner.zero_shot_react_planner_comm import "
                            "ZeroShotReactPlanner as ZeroShotReactPlannerComm") for l in lines]
    ordered = sorted(imports, key=rank)  # stable: non-base imports keep their order
    if ordered == imports and "".join(lines) == p.read_text():
        return
    head = [l for l in lines if not l.startswith("from habitat_llm.planner.")]
    p.write_text("".join(head) + "".join(ordered))
    print("reordered", p)


PARTNR_HABITAT_LAB = "094d6be2f9d057e4781a68ae792132895fd4d3d0"  # partnr-planner's submodule pin


def pin_habitat_lab(llawco: str) -> None:
    """LLawCo's install guide clones habitat-lab main (unpinned); main now expects a newer habitat-sim
    than the 0.3.3 LLawCo itself requires (e.g. `sim.sensors`, `sim.get_sensor`). Check out the
    commit upstream PARTNR pins, which matches habitat-sim 0.3.3 (editable install: no reinstall)."""
    import subprocess
    lab = Path(llawco) / "third_party/habitat-lab"
    head = subprocess.run(["git", "-C", str(lab), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if head == PARTNR_HABITAT_LAB:
        return
    subprocess.run(["git", "-C", str(lab), "checkout", "--", "."], check=True)  # drop local edits
    subprocess.run(["git", "-C", str(lab), "checkout", "-q", PARTNR_HABITAT_LAB], check=True)
    print("habitat-lab pinned to", PARTNR_HABITAT_LAB)


def main(partnr: str, llawco: str) -> None:
    fix_planner_init(llawco)
    pin_habitat_lab(llawco)
    src = Path(partnr) / "habitat_llm/agent/env"
    dst = Path(llawco) / "habitat_llm/agent/env"
    if not dst.exists():
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
        print("copied", src, "->", dst)
    p = dst / "environment_interface.py"
    s = p.read_text()
    if DEVICE_OLD in s:  # independent of the speech patch, so older patched copies get it too
        s = s.replace(DEVICE_OLD, DEVICE_NEW, 1)
        p.write_text(s)
        print("device fallback added", p)
    old_events = '            batch["events"] = [torch.tensor([ord(c) for c in e], dtype=torch.int64) for e in events]\n'
    if old_events in s:  # earlier version of this patch: list of tensors (TensorDict rejects it)
        s = s.replace(old_events, PARSE_NEW.split("        if events:\n", 1)[1].split("            self._p2f_events")[0], 1)
        p.write_text(s)
        print("events encoding updated", p)
    if MARK in s:
        print("already patched", p)
        return
    assert STEP_OLD in s and PARSE_OLD in s, "upstream environment_interface.py changed; update the patch"
    s = s.replace(STEP_OLD, STEP_NEW, 1).replace(PARSE_OLD, PARSE_NEW, 1)
    for imp in ("import numpy as np", "import torch"):
        if f"\n{imp}\n" not in s:
            s = s.replace("\nimport ", f"\n{imp}\nimport ", 1)
    p.write_text(s)
    print("patched", p)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
