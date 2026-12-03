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


def patch_v5(root: Path, p2f_src: str) -> None:
    """v5 conditions (P2F_SPEECH_ACTS=v5 | check; p2f.partnr.commitments): message-time multi-act rendering
    (v5 only) and a decision-time gate on Done[] / repeated Wait[] (v5: grounded in the agent's own world
    graph; check: generic text at the same moments). A gated action is replaced by one Wait step and the
    planner replans with the feedback as its error buffer (LLawCo's own parse-failure path)."""
    p = root / "habitat_llm/planner/roco_planner_comm.py"
    s = p.read_text()
    if f"{MARK}: v5" in s:
        return
    edits = [
        # 1. message-time rendering for v5 (check keeps LLawCo's stock rendering)
        ('        _mode = _os.getenv("P2F_SPEECH_ACTS", "0")\n',
         f'''        _mode = _os.getenv("P2F_SPEECH_ACTS", "0")
        if _mode == "v5":  {MARK}: v5 rendering
            import sys as _sys
            if {p2f_src!r} not in _sys.path:
                _sys.path.insert(0, {p2f_src!r})
            from p2f.partnr.commitments import CommitmentTracker
            events = []
            while len(self.speech_events_history) > 0:
                events.append(self.speech_events_history.pop(0))
            if not hasattr(self, "_p2f_v5"):
                self._p2f_v5 = CommitmentTracker.from_env("v5")
            return self._p2f_v5.render(events)
'''),
        # 2. per-episode reset
        ("            del self._p2f\n",
         f"            del self._p2f\n        if hasattr(self, \"_p2f_v5\"):  {MARK}: v5 reset\n"
         "            del self._p2f_v5\n"),
        # 3. decision-time gate
        ("            self.trace += prompt_addition\n\n",
         f"            self.trace += prompt_addition\n            _p2f_fb = self._p2f_gate(llm_response, world_graph)  "
         f"{MARK}: v5 gate\n\n"),
        ("            self.is_done = (self.check_if_agent_done(llm_response)) or (\n",
         "            self.is_done = (not _p2f_fb and self.check_if_agent_done(llm_response)) or (\n"),
        ("            high_level_actions = self.actions_parser(self.agents, llm_response, self.params)\n",
         "            high_level_actions = ({a.uid: (\"Wait\", None, None) for a in self.agents} if _p2f_fb else\n"
         "                                  self.actions_parser(self.agents, llm_response, self.params))\n"),
        ('            print(f"\\n\\n[DEBUG] Now Executing: {high_level_actions}\\n\\n")\n',
         f'''            if _p2f_fb:  {MARK}: v5 gated action -> one Wait step, then replan with the feedback
                replan_required = True
                self.current_error_buffer = _p2f_fb
            print(f"\\n\\n[DEBUG] Now Executing: {{high_level_actions}}\\n\\n")
'''),
        ("    def get_next_action(\n",
         f'''    def _p2f_gate(self, llm_response, world_graph):  {MARK}: v5 gate method
        import os as _os
        import re as _re
        import sys as _sys
        mode = _os.getenv("P2F_SPEECH_ACTS", "0")
        if mode not in ("v5", "check") or self._is_talk_turn(self.step_id) or self._is_listening_turn(self.step_id):
            return None
        if {p2f_src!r} not in _sys.path:
            _sys.path.insert(0, {p2f_src!r})
        from p2f.partnr.commitments import CommitmentTracker
        if not hasattr(self, "_p2f_v5"):
            self._p2f_v5 = CommitmentTracker.from_env(mode)
        if self.check_if_agent_done(llm_response):
            action = "Done"
        else:
            names = _re.findall(r"\\b([A-Z][A-Za-z]*)\\[", llm_response)
            action = names[-1] if names else ""
        uid = self._agents[0].uid
        try:
            descr = get_objects_descr(world_graph[uid], uid, include_room_name=True)
        except Exception:  # noqa: BLE001
            descr = ""
        fb = self._p2f_v5.on_decision(action, descr)
        if fb:
            print(f"[p2f] gate {{mode}} {{action}} at step {{self.step_id}}: {{fb[:200]!r}}")
        return fb

    def get_next_action(
'''),
    ]
    for old, new in edits:
        assert s.count(old) == 1, f"roco_planner_comm changed; update patch_v5: {old[:60]!r}"
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", p)


def patch_v5_oracle(root: Path) -> None:
    """v5gate condition (P2F_SPEECH_ACTS=v5gate): the v5 gate with messages parsed silently (the planner sees
    LLawCo's stock dialogue), isolating the decision-time gate from message-time rendering.
    oracle condition (P2F_SPEECH_ACTS=oracle): identical to v5 (same parsing, rendering and gate moments) except
    that the gate grounds partner commitments in the simulator's FULL world graph (privileged ground truth)
    instead of the agent's own partial one: an upper bound on what decision-time grounding can rescue."""
    p = root / "habitat_llm/planner/roco_planner_comm.py"
    s = p.read_text()
    if f"{MARK}: oracle" in s:
        return
    edits = [
        (f'        if _mode == "v5":  {MARK}: v5 rendering\n',
         f'        if _mode in ("v5", "oracle", "v5gate"):  {MARK}: v5 rendering ({MARK}: oracle)\n'),
        ('                self._p2f_v5 = CommitmentTracker.from_env("v5")\n',
         '                self._p2f_v5 = CommitmentTracker.from_env("v5gate" if _mode == "v5gate" else "v5")\n'),
        ('        if mode not in ("v5", "check") or self._is_talk_turn',
         '        if mode not in ("v5", "check", "oracle", "v5gate") or self._is_talk_turn'),
        ("            self._p2f_v5 = CommitmentTracker.from_env(mode)\n",
         '            self._p2f_v5 = CommitmentTracker.from_env(mode if mode in ("check", "v5gate") else "v5")\n'),
        ("            descr = get_objects_descr(world_graph[uid], uid, include_room_name=True)\n",
         f"""            _g = world_graph[uid]
            if mode == "oracle":  {MARK}: oracle grounding in the true (full) world graph
                _full = getattr(getattr(self, "env_interface", None), "full_world_graph", None)
                if not getattr(self, "_p2f_oracle_logged", False):
                    print(f"[p2f] oracle graph: {{'full' if _full is not None else 'FALLBACK own'}}")
                    self._p2f_oracle_logged = True
                _g = _full if _full is not None else _g
            descr = get_objects_descr(_g, uid, include_room_name=True)
"""),
        (f"        if hasattr(self, \"_p2f_v5\"):  {MARK}: v5 reset\n            del self._p2f_v5\n",
         f"        if hasattr(self, \"_p2f_v5\"):  {MARK}: v5 reset\n            del self._p2f_v5\n"
         f"        self._p2f_oracle_logged = False  {MARK}: oracle reset\n"),
    ]
    for old, new in edits:
        assert s.count(old) == 1, f"patch_v5 output changed; update patch_v5_oracle: {old[:60]!r}"
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", p)


def patch_full(root: Path, p2f_src: str) -> None:
    """P2F_SPEECH_ACTS = full | advice | evu (p2f.partnr.full_belief). Messages are shown unchanged; one summary block is
    added to the prompt of EACH action decision and is not kept in the growing prompt. Optional P2F_ONLY_AGENT=<uid> gives
    the summary to one robot only. P2F_THINKING=1 turns thinking on (same sampling as the simulator runs)."""
    p = root / "habitat_llm/planner/roco_planner_comm.py"
    s = p.read_text()
    if f"{MARK}: full" not in s:
        edits = [
            ('        _mode = _os.getenv("P2F_SPEECH_ACTS", "0")\n',
             f'''        _mode = _os.getenv("P2F_SPEECH_ACTS", "0")
        if _mode in ("full", "advice", "evu"):  {MARK}: full
            events = []
            while len(self.speech_events_history) > 0:
                events.append(self.speech_events_history.pop(0))
            return self._p2f_full_state(_mode).ingest(events)
'''),
            ("            del self._p2f\n",
             f"            del self._p2f\n        if hasattr(self, \"_p2f_full\"):  {MARK}: full reset\n"
             "            del self._p2f_full\n"),
            ('''        self.planner_prompt_to_save = planner_prompt
        # Generate response
''', f'''        planner_prompt = self._p2f_full_prompt(planner_prompt, world_graph)  {MARK}: full summary at this decision
        self.planner_prompt_to_save = planner_prompt
        # Generate response
'''),
            ("    def get_talk_input(self, prompt):\n", f'''    def _p2f_full_state(self, mode):  {MARK}: full state
        import sys as _sys
        if {p2f_src!r} not in _sys.path:
            _sys.path.insert(0, {p2f_src!r})
        from p2f.partnr.full_belief import VERSION, FullBelief
        if not hasattr(self, "_p2f_full"):
            self._p2f_full = FullBelief.from_env(mode)
            print(f"[p2f] full_belief {{VERSION}} mode={{mode}}")
        return self._p2f_full

    def _p2f_full_prompt(self, prompt, world_graph):
        import os as _os
        mode = _os.getenv("P2F_SPEECH_ACTS", "0")
        uid = self._agents[0].uid
        only = _os.getenv("P2F_ONLY_AGENT", "")
        if mode not in ("full", "advice", "evu") or (only != "" and str(uid) != only):
            return prompt
        try:
            descr = get_objects_descr(world_graph[uid], uid, include_room_name=True)
        except Exception as e:  # noqa: BLE001  (counted in the logs; the block is still shown)
            print(f"[p2f] full objects error: {{e!r}}")
            descr = ""
        block = self._p2f_full_state(mode).summary(descr)
        if not block:
            return prompt
        print(f"[p2f] full block step={{self.step_id}} uid={{uid}} chars={{len(block)}}")
        tag = self.planner_config.llm.assistant_tag
        head = prompt[: len(prompt) - len(tag)] if tag and prompt.endswith(tag) else prompt
        return (head + self.planner_config.llm.user_tag + "\\n" + block + "\\n" + self.planner_config.llm.eot_tag
                + (tag if head != prompt else ""))

    def get_talk_input(self, prompt):
'''),
        ]
        for old, new in edits:
            assert s.count(old) == 1, f"update patch_full: {old[:60]!r} x{s.count(old)}"
            s = s.replace(old, new)
        p.write_text(s)
        print("patched", p)
    p = root / "habitat_llm/llm/openai_chat.py"
    s = p.read_text()
    if f"{MARK}: thinking" not in s:
        old = '''                model=os.getenv("P2F_MODEL", params["model"]), messages=messages, temperature=0, seed=0,
                max_tokens=params.get("max_tokens", 250), stop=[stop] if stop else None,
                extra_body={} if os.getenv("P2F_NO_TEMPLATE_KWARGS") else
                {"chat_template_kwargs": {"enable_thinking": False}})  # Mistral's template rejects the kwarg
'''
        assert s.count(old) == 1, "openai_chat changed; update patch_full"
        new = f'''                model=os.getenv("P2F_MODEL", params["model"]), messages=messages,
                seed=int(os.getenv("P2F_SEED", "0")),  {MARK}: thinking
                **(dict(temperature=0.6, top_p=0.95, max_tokens=params.get("max_tokens", 250) + 6000) if os.getenv("P2F_THINKING") == "1"
                   else dict(temperature=0, max_tokens=params.get("max_tokens", 250), stop=[stop] if stop else None)),
                extra_body={{}} if os.getenv("P2F_NO_TEMPLATE_KWARGS") else
                {{"chat_template_kwargs": {{"enable_thinking": os.getenv("P2F_THINKING") == "1"}}}})
'''
        p.write_text(s.replace(old, new))
        print("patched", p)


if __name__ == "__main__":
    root, p2f_src = Path(sys.argv[1]), sys.argv[2]
    patch_dialogue(root, p2f_src)
    patch_openai_chat(root)
    patch_reset(root)
    patch_bookkeeping(root)
    patch_v5(root, p2f_src)
    patch_v5_oracle(root)
    patch_full(root, p2f_src)
