"""Patch an EnactToM checkout for our embodied validation runs (idempotent).

1. EnvironmentInterface: fall back to a CPU torch device when torch has no CUDA (our Habitat env
   uses CPU torch wheels; rendering still runs on the GPU through EGL).
2. LLMPlanner._consume_agent_messages: when P2F_SPEECH_ACTS is set (see adapter.render_enacttom), render each agent's newly received
   messages through p2f.partnr.adapter.SpeechActDialogue (one ledger per receiving agent): every
   message is tagged with its speech act and followed by the ledger of teammate plans that are not
   yet done, requests, and unverified reports. Otherwise the stock "Agent_k said: ..." text is kept.
3. OpenAIChat (chat-completions path): when P2F_DECODING=1, decode as in Stage 1 -- temperature
   P2F_TEMPERATURE (default 0), seed 0, thinking switch from P2F_THINKING (default off) -- the
   same for every condition.
4. run_habitat_benchmark: when P2F_CHATTY=1, append one communication-style instruction to every
   agent's task instruction (identical across dialogue conditions): announce what you are about to do
   and tell teammates when you think you have finished -- the way human teammates talk. Used for the
   "plan-announcing" Stage 2 experiment, because stock EnactToM agents almost never announce plans.

    python scripts/stage2/patch_enacttom.py /path/to/EnactTom
Runtime env: P2F_SPEECH_ACTS=1 P2F_SRC=<repo>/src P2F_BASE_URL=<vLLM /v1> P2F_MODEL=<served model>
"""

from __future__ import annotations

import sys
from pathlib import Path

MARK = "# >>> p2f patch"


def patch_device(root: Path) -> None:
    p = root / "habitat_llm/agent/env/environment_interface.py"
    s = p.read_text()
    if MARK in s or "p2f: CPU-only torch build" in s:
        s = s.replace("  # p2f: CPU-only torch build", f"  {MARK}: CPU-only torch build")
        p.write_text(s)
        return
    old = '        if conf.device == "cpu":\n'
    assert old in s, "environment_interface.py changed; update the patch"
    p.write_text(s.replace(old, f'        if conf.device == "cpu" or not torch.cuda.is_available():  {MARK}: CPU-only torch build\n', 1))
    print("patched", p)


HELPER = f"""

{MARK}: speech-act-aware dialogue (condition logic lives in p2f.partnr.adapter)
def _p2f_render(planner, uid, new_msgs, mode):
    import os as _os
    import sys as _sys
    if _os.environ.get("P2F_SRC") and _os.environ["P2F_SRC"] not in _sys.path:
        _sys.path.insert(0, _os.environ["P2F_SRC"])
    from p2f.partnr.adapter import render_enacttom
    return render_enacttom(planner.__dict__.setdefault("_p2f_dialogues", {{}}), uid, new_msgs, mode)
"""


def patch_planner(root: Path) -> None:
    p = root / "habitat_llm/planner/llm_planner.py"
    s = p.read_text()
    if MARK in s:
        return
    old = '''            formatted = "\\n".join(
                [f"Agent_{msg['from']} said: {msg['message']}" for msg in new_msgs]
            )
'''
    new = f'''            {MARK}
            import os as _os
            _mode = _os.environ.get("P2F_SPEECH_ACTS", "0")
            if _mode not in ("", "0", "raw"):
                formatted = _p2f_render(self, agent.uid, new_msgs, _mode)
            else:
                formatted = "\\n".join(
                    [f"Agent_{{msg['from']}} said: {{msg['message']}}" for msg in new_msgs]
                )
'''
    assert old in s, "llm_planner.py changed; update the patch"
    p.write_text(s.replace(old, new, 1) + HELPER)
    print("patched", p)


def patch_decoding(root: Path) -> None:
    p = root / "habitat_llm/llm/openai_chat.py"
    s = p.read_text()
    if MARK in s:
        return
    old = (
        '            completion_kwargs["temperature"] = temperature\n'
        "\n"
        "            response = self.client.chat.completions.create(**completion_kwargs)\n"
    )
    new = (
        '            completion_kwargs["temperature"] = temperature\n'
        f"            {MARK}: Stage-1 decoding, identical for every condition\n"
        '            if os.getenv("P2F_DECODING") == "1":\n'
        '                completion_kwargs["temperature"] = float(os.getenv("P2F_TEMPERATURE", "0"))\n'
        '                completion_kwargs["seed"] = 0\n'
        '                completion_kwargs["extra_body"] = {"chat_template_kwargs": {\n'
        '                    "enable_thinking": os.getenv("P2F_THINKING", "0") == "1"}}\n'
        "\n"
        "            response = self.client.chat.completions.create(**completion_kwargs)\n"
    )
    assert old in s, "openai_chat.py changed; update the patch"
    p.write_text(s.replace(old, new, 1))
    print("patched", p)


CHATTY = ("[Teamwork]: Communicate with your teammates the way human teammates do: before you start a "
          "subtask, tell the relevant teammate what you are about to do (for example, \"I'll put the box on the "
          "bench\"), and tell them when you think you have finished it.")


def patch_instruction(root: Path) -> None:
    p = root / "enacttom/examples/run_habitat_benchmark.py"
    s = p.read_text()
    if MARK in s:
        return
    old = "        instruction = task_to_instruction(task, run_mode=run_mode)\n"
    new = old + (
        f"        {MARK}: communication-style intervention, identical across dialogue conditions\n"
        '        if os.getenv("P2F_CHATTY") == "1":\n'
        f"            instruction = {{k: v + \"\\n\\n\" + {CHATTY!r} for k, v in instruction.items()}}\n"
    )
    assert old in s, "run_habitat_benchmark.py changed; update the patch"
    if "\nimport os\n" not in s:
        s = "import os\n" + s
    p.write_text(s.replace(old, new, 1))
    print("patched", p)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    patch_device(root)
    patch_planner(root)
    patch_decoding(root)
    patch_instruction(root)
