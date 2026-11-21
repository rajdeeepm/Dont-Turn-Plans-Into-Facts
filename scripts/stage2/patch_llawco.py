"""Patch a LLawCo checkout for our Stage 2 runs (idempotent).

1. OpenAIChat: allow a plain OpenAI-compatible endpoint (our vLLM servers) instead of Azure,
   selected by OPENAI_BASE_URL.
2. RoCo/comm planner `new_dialogue`: when P2F_SPEECH_ACTS=1, render received messages through
   p2f.partnr.adapter.SpeechActDialogue (typed speech acts + ledger of plans/reports).

    python scripts/stage2/patch_llawco.py /path/to/llawco/LLawCo_partnr /path/to/p2f/src
"""

from __future__ import annotations

import sys
from pathlib import Path

MARK = "# >>> p2f patch"


def patch_openai_chat(root: Path) -> None:
    p = root / "habitat_llm/llm/openai_chat.py"
    s = p.read_text()
    if MARK in s:  # already patched: upgrade the thinking-off kwarg to be optional (no-op if done)
        old_eb = '                extra_body={"chat_template_kwargs": {"enable_thinking": False}})\n'
        if old_eb in s:
            p.write_text(s.replace(old_eb, '''                extra_body={} if os.getenv("P2F_NO_TEMPLATE_KWARGS") else
                {"chat_template_kwargs": {"enable_thinking": False}})  # Mistral's template rejects the kwarg
'''))
            print("upgraded", p)
        return
    old_client = """        self.client = AzureOpenAI(
            api_version="2024-06-01",
            api_key=api_key,
            azure_endpoint=f"https://{endpoint}",
        )
"""
    new_client = f"""        {MARK}: plain OpenAI-compatible endpoint (vLLM) when OPENAI_BASE_URL is set
        if os.getenv("OPENAI_BASE_URL"):
            from openai import OpenAI as _OpenAI
            self.client = _OpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=api_key)
        else:
            self.client = AzureOpenAI(
                api_version="2024-06-01",
                api_key=api_key,
                azure_endpoint=f"https://{{endpoint}}",
            )
"""
    old_call = """        text_response = self.client.chat.completions.create(model=params["model"], messages=messages)
"""
    new_call = """        if os.getenv("OPENAI_BASE_URL"):  # same decoding as Stage 1: greedy, seeded, thinking off
            text_response = self.client.chat.completions.create(
                model=os.getenv("P2F_MODEL", params["model"]), messages=messages, temperature=0, seed=0,
                max_tokens=params.get("max_tokens", 250), stop=[stop] if stop else None,
                extra_body={} if os.getenv("P2F_NO_TEMPLATE_KWARGS") else
                {"chat_template_kwargs": {"enable_thinking": False}})  # Mistral's template rejects the kwarg
        else:
            text_response = self.client.chat.completions.create(model=params["model"], messages=messages)
"""
    assert old_client in s and old_call in s, "openai_chat.py changed; update the patch"
    s = s.replace(old_client, new_client).replace(old_call, new_call)
    p.write_text(s)
    print("patched", p)


def patch_dialogue(root: Path, p2f_src: str) -> None:
    p = root / "habitat_llm/planner/roco_planner_comm.py"
    s = p.read_text()
    v1 = '        if _os.getenv("P2F_SPEECH_ACTS") == "1":\n'
    if MARK in s and v1 not in s:
        return
    if MARK in s:  # upgrade the v1 hook (ours only) to the 3-condition hook
        a = s.index("        " + MARK)
        b = s.index('return self._p2f.render(events, getattr(self, "_p2f_entities", None))\n', a)
        b = s.index("\n", b) + 1
        s = s[:a] + s[b:]
    old = '''    @property
    def new_dialogue(self):
        """Returns a string listing the agent's unused dialogue history."""
'''
    new = f'''    @property
    def new_dialogue(self):
        """Returns a string listing the agent's unused dialogue history."""
        {MARK}
        import os as _os
        _mode = _os.getenv("P2F_SPEECH_ACTS", "0")
        if _mode in ("1", "ours", "prompt"):
            import sys as _sys
            if {p2f_src!r} not in _sys.path:
                _sys.path.insert(0, {p2f_src!r})
            from p2f.partnr.adapter import REMINDER, SpeechActDialogue
            events = []
            while len(self.speech_events_history) > 0:
                events.append(self.speech_events_history.pop(0))
            if _mode == "prompt":  # prompt-only control: stock rendering + one fixed reminder
                if not events:
                    return "Empty."
                return "\\n".join(f"Step {{e['step']}}, {{e['source']}}:\\"\\"{{e['content']}}\\"\\"" for e in events) \\
                    + "\\n" + REMINDER
            if not hasattr(self, "_p2f"):
                self._p2f = SpeechActDialogue.from_env()
            return self._p2f.render(events, getattr(self, "_p2f_entities", None))
'''
    assert old in s, "new_dialogue signature changed; update the patch"
    s = s.replace(old, new)
    p.write_text(s)
    print("patched", p)


def patch_reset(root: Path) -> None:
    """The planner object lives for a whole chunk of episodes and LLawCo calls planner.reset() between them;
    our ledger must be cleared there too, or partner plans from the previous episode leak into the next."""
    p = root / "habitat_llm/planner/roco_planner_comm.py"
    s = p.read_text()
    if f"{MARK}: per-episode ledger reset" in s:
        return
    old = "        self.talk_counter = 0\n        self.speech_events_history = []\n"
    assert s.count(old) == 1, "roco_planner_comm.reset changed; update the patch"
    s = s.replace(old, old + f"        if hasattr(self, \"_p2f\"):  {MARK}: per-episode ledger reset\n"
                              "            del self._p2f\n")
    p.write_text(s)
    print("patched", p)


def patch_bookkeeping(root: Path) -> None:
    """LLawCo's own world-graph bookkeeping crashes the episode on some model outputs that the simulator has
    already handled: e.g. a free-text 'Thought: I have successfully placed ...[x]' parses as a tool name, the
    simulator answers 'Tool "Thought: I have successfully placed ..." not found', and update_by_action, which
    tests `"success" in response` and `"place" in name`, then splits the arguments as a Place and raises.
    Likewise get_world_descr raises for an object with no parent in an agent's partial graph. Both now
    degrade (skip that graph update / describe the object as "unknown"). Only code paths that previously
    raised are affected, so every episode that did not crash runs exactly as before."""
    p = root / "habitat_llm/world_model/dynamic_world_graph.py"
    s = p.read_text()
    if f"{MARK}: bookkeeping" not in s:
        s += f'''

{MARK}: bookkeeping -- a failed action-based graph update is skipped (and logged), not fatal
def _p2f_safe(fn):
    import functools

    @functools.wraps(fn)
    def wrapper(self, *a, **k):
        try:
            return fn(self, *a, **k)
        except Exception as e:  # noqa: BLE001 -- previously this aborted the whole episode
            self._logger.warning(f"[p2f] skipped world-graph update {{fn.__name__}}{{a[:2]}}: {{e!r}}")
            return None
    return wrapper


for _n in ("update_by_action", "update_by_other_agent_action", "update_non_privileged_graph_by_action",
           "update_non_privileged_graph_by_other_agent_action"):
    if hasattr(DynamicWorldGraph, _n):
        setattr(DynamicWorldGraph, _n, _p2f_safe(getattr(DynamicWorldGraph, _n)))
'''
        p.write_text(s)
        print("patched", p)
    p = root / "habitat_llm/world_model/world_graph.py"
    s = p.read_text()
    if f"{MARK}: no parent" not in s:
        old = '                else:\n                    raise ValueError(f"Object {obj.name} has no parent")\n'
        assert s.count(old) == 1, "world_graph.get_world_descr changed; update the patch"
        s = s.replace(old, f'                else:  {MARK}: no parent -> "unknown" (was: ValueError, episode aborted)\n'
                           '                    objs_info += obj.name + ": " + "unknown" + "\\n"\n')
        p.write_text(s)
        print("patched", p)


if __name__ == "__main__":
    root, p2f_src = Path(sys.argv[1]), sys.argv[2]
    patch_dialogue(root, p2f_src)
    patch_openai_chat(root)
    patch_reset(root)
    patch_bookkeeping(root)
