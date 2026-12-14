"""Patch a LLawCo checkout for our Stage 2 runs (idempotent).

1. OpenAIChat: allow a plain OpenAI-compatible endpoint (our vLLM servers) instead of Azure,
   selected by OPENAI_BASE_URL.
2. RoCo/comm planner `new_dialogue`: when P2F_SPEECH_ACTS=1, render received messages through
   p2f.partnr.adapter.SpeechActDialogue (typed speech acts + ledger of plans/reports).

    python scripts/stage2/patch_llawco.py /path/to/llawco/LLawCo_partnr /path/to/p2f/src
"""

from __future__ import annotations

import re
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


S0_TALK = '''    def _p2f_talk_block(self, world_graph):  MARK: s0 talk hook
        import os as _os
        mode = _os.getenv("P2F_SPEECH_ACTS", "0")
        uid = self._agents[0].uid
        only = _os.getenv("P2F_ONLY_AGENT", "")
        if _os.getenv("P2F_TALK_HOOK") != "1" or mode not in ("full", "advice", "evu") or (only != "" and str(uid) != only):
            return ""
        try:
            descr = get_objects_descr(world_graph[uid], uid, include_room_name=True)
        except Exception as e:  # noqa: BLE001
            print(f"[p2f] full objects error: {e!r}")
            descr = ""
        block = self._p2f_full_state(mode).summary(descr, self.step_id)
        if not block:
            return ""
        print(f"[p2f] talk block step={self.step_id} uid={uid} chars={len(block)}")
        return "\\n" + block + "\\n"

    def _p2f_note_results(self, responses):  MARK: s0 negative evidence
        import os as _os
        if _os.getenv("P2F_SPEECH_ACTS", "0") not in ("full", "advice") or not hasattr(self, "_p2f_full"):
            return
        for uid, resp in (responses or {}).items():
            act = (getattr(self, "last_high_level_actions", None) or {}).get(uid)
            if act and act[0] == "Explore" and resp and "Successful" in str(resp):
                self._p2f_full.note_explored(str(act[1]), self.step_id)
                print(f"[p2f] explored uid={uid} step={self.step_id} room={act[1]}")

'''


def patch_s0(root: Path, p2f_src: str) -> None:
    """Roadmap Stage 0 (Dec 4), on top of the earlier patches, in a SEPARATE checkout (LLawCo_s0); every condition:
    1. message delivery: LLawCo read its queue twice per step (`new_dialogue` pops the events), so the talk prompt got
       "Empty."; now the queue is read once and the same text goes to the action prompt and the talk prompt;
    2. P2F_TALK_HOOK=1: the method's block (full / advice / evu) is also shown in the talk prompt, so the method can shape
       the negotiation (off by default: it is its own comparison);
    3. negative evidence: the robot's own successful Explore[room] is passed to the belief tracker;
    4. logs: why each agent stopped ([p2f] stop), answers cut off by the token limit ([p2f] llm cut off), dialogue
       delivered ([p2f] delivered), world-graph updates skipped and objects without a parent (printed);
    5. the p2f code path baked into the earlier patches is replaced by `p2f_src` (review 01: the checkout imported the
       OLD repo/src); a malformed speech event is skipped instead of dropping every later event of that step."""
    tag = f"{MARK}: s0"
    p = root / "habitat_llm/planner/roco_planner_comm.py"
    s = p.read_text()
    s2 = re.sub(r"'(/[^']*/cse595_project/repo(?:_s[0-9]+)?/src)'", repr(p2f_src), s)
    if s2 != s:
        p.write_text(s2)
        print("p2f src ->", p2f_src)
        s = s2
    if tag not in s:
        edits = [
            ("    def _add_dialogue_history_to_prompt(self):\n",
             f"    def _add_dialogue_history_to_prompt(self):\n        _p2f_d = self.new_dialogue  {tag} read the queue once\n"
             "        print(f\"[p2f] delivered step={self.step_id} uid={self._agents[0].uid} "
             "lines={0 if _p2f_d == 'Empty.' else len(_p2f_d.splitlines())}\")\n", 1),
            ("            dialogue=self.new_dialogue,\n", "            dialogue=_p2f_d,\n", 2),
            ("            message_prompt = self.curr_message_prompt + self.message_prompt_post\n",
             "            message_prompt = self.curr_message_prompt + self._p2f_talk_block(world_graph) + "
             f"self.message_prompt_post  {tag} talk hook\n", 1),
            ("        print_str += self._add_responses_to_prompt(responses)\n",
             f"        self._p2f_note_results(responses)  {tag} negative evidence\n"
             "        print_str += self._add_responses_to_prompt(responses)\n", 1),
            ("            self.replanning_count += 1\n",
             f"            self.replanning_count += 1\n            if self.is_done:  {tag} stop reason\n"
             "                print(f\"[p2f] stop uid={self._agents[0].uid} step={self.step_id} "
             "done={self.check_if_agent_done(llm_response)} cap={self.replanning_count - 1 == self.planner_config.replanning_threshold}\")\n", 1),
            ("    def get_talk_input(self, prompt):\n", S0_TALK.replace("MARK:", f"{MARK}:") +
             "    def get_talk_input(self, prompt):\n", 1),
            ("        block = self._p2f_full_state(mode).summary(descr)\n",
             "        block = self._p2f_full_state(mode).summary(descr, self.step_id)\n", 1),
            ("        print(f\"[p2f] full block step={self.step_id} uid={uid} chars={len(block)}\")\n",
             "        print(f\"[p2f] full block step={self.step_id} uid={uid} chars={len(block)}\")\n"
             f"        if _os.getenv('P2F_LOG_BLOCKS') == '1':  {tag} audit: the whole block\n"
             "            print('[p2f] BLOCK BEGIN\\n' + block + '\\n[p2f] BLOCK END')\n", 1),
            ("            if sep_token not in decoded or len(decoded.split(sep_token)) != 2:\n                return speech_events\n",
             f"            if sep_token not in decoded or len(decoded.split(sep_token)) != 2:  {tag} skip, do not drop the rest\n"
             "                print(f\"[p2f] malformed speech event skipped: {decoded[:80]!r}\")\n                continue\n", 1),
            ("            print(f\"[p2f] full_belief {VERSION} mode={mode}\")\n",
             "            import p2f.partnr.full_belief as _fb\n"
             "            print(f\"[p2f] full_belief {VERSION} mode={mode} file={_fb.__file__}\")\n", 1),
        ]
        for old, new, n in edits:
            assert s.count(old) == n, f"update patch_s0: {old[:60]!r} x{s.count(old)}"
            s = s.replace(old, new)
        p.write_text(s)
        print("patched", p)
    p = root / "habitat_llm/llm/openai_chat.py"
    s = p.read_text()
    if tag not in s:
        old = "        text_response = text_response.choices[0].message.content\n"
        assert s.count(old) == 1, "openai_chat changed; update patch_s0"
        s = s.replace(old, f"        if getattr(text_response.choices[0], 'finish_reason', None) == 'length':  {tag} cut-off log\n"
                           "            print(f\"[p2f] llm cut off at max_tokens: "
                           "{str(text_response.choices[0].message.content)[-120:]!r}\")\n" + old +
                       f"        if os.getenv('P2F_THINKING') == '1':  {tag} drop the reasoning, keep the answer (as in Stage 1)\n"
                       "            import re as _re\n"
                       "            _raw = text_response or ''\n"
                       "            text_response = _re.sub(r'<think>.*?</think>', '', _raw, flags=_re.S)\n"
                       "            if '</think>' in text_response:  # template opened <think> in the prompt\n"
                       "                text_response = text_response.split('</think>')[-1]\n"
                       "            text_response = text_response.lstrip()\n"
                       "            print(f\"[p2f] thinking chars={len(_raw) - len(text_response)} answer={text_response[:80]!r}\")\n")
        p.write_text(s)
        print("patched", p)
    p = root / "habitat_llm/world_model/dynamic_world_graph.py"
    s = p.read_text()
    old = '            self._logger.warning(f"[p2f] skipped world-graph update {fn.__name__}{a[:2]}: {e!r}")\n'
    if tag not in s:
        assert s.count(old) == 1, "patch_bookkeeping output changed; update patch_s0"
        s = s.replace(old, old + f'            print(f"[p2f] graph-skip {{fn.__name__}}: {{e!r}}")  {tag}\n')
        p.write_text(s)
        print("patched", p)
    p = root / "habitat_llm/world_model/world_graph.py"
    s = p.read_text()
    old = (f'                else:  {MARK}: no parent -> "unknown" (was: ValueError, episode aborted)\n'
           '                    objs_info += obj.name + ": " + "unknown" + "\\n"\n')
    if tag not in s:
        assert s.count(old) == 1, "patch_bookkeeping output changed; update patch_s0"
        s = s.replace(old, old + f'                    print(f"[p2f] no parent for {{obj.name}}")  {tag}\n')
        p.write_text(s)
        print("patched", p)


def patch_oracle_s0(root: Path) -> None:
    """Roadmap Stage 2 (diagnostic, privileged): P2F_ORACLE=state builds the belief block from the simulator's TRUE world
    graph (env_interface.full_world_graph) instead of the robot's own map; mode 'state' (P2F_SPEECH_ACTS=state) shows only
    those true locations, with stock dialogue and no labels or advice. Applied after patch_s0. Never a deployable method."""
    tag = f"{MARK}: o2"
    p = root / "habitat_llm/planner/roco_planner_comm.py"
    s = p.read_text()
    if tag in s:
        return
    edits = [
        ('        if _mode in ("full", "advice", "evu"):  ' + MARK + ': full\n',
         '        if _mode in ("full", "advice", "evu", "state"):  ' + MARK + f': full ({tag})\n', 1),
        ('mode not in ("full", "advice", "evu") or (only != ""', 'mode not in ("full", "advice", "evu", "state") or (only != ""', 2),
        ("            descr = get_objects_descr(world_graph[uid], uid, include_room_name=True)\n",
         "            descr = self._p2f_descr(world_graph, uid)\n", 2),
        ("    def _p2f_talk_block(self, world_graph):", f'''    def _p2f_descr(self, world_graph, uid):  {tag}
        import os as _os
        g = world_graph[uid]
        if _os.getenv("P2F_ORACLE") == "state":
            full = getattr(getattr(self, "env_interface", None), "full_world_graph", None)
            if not getattr(self, "_p2f_o2_logged", False):
                print(f"[p2f] oracle state graph: {{'full' if full is not None else 'MISSING (own map used)'}}")
                self._p2f_o2_logged = True
            g = full if full is not None else g
        return get_objects_descr(g, uid, include_room_name=True)

    def _p2f_talk_block(self, world_graph):''', 1),
        (f"        if hasattr(self, \"_p2f_v5\"):  {MARK}: v5 reset\n",
         f"        self._p2f_o2_logged = False  {tag} reset\n        if hasattr(self, \"_p2f_v5\"):  {MARK}: v5 reset\n", 1),
    ]
    for old, new, n in edits:
        assert s.count(old) == n, f"update patch_oracle_s0: {old[:60]!r} x{s.count(old)}"
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", p)


def patch_s0b(root: Path) -> None:
    """Stage 0 follow-up (review 02), after patch_s0 and patch_oracle_s0:
    the robot's map is read at message time (so a commitment knows what already held); oracle runs mark the tracker as
    oracle and FAIL if the true graph is missing (no silent fallback); a stop is 'done' only if Done[] was accepted (not
    vetoed by a gate); a speech event from an unparseable sender is skipped, not fatal; an unclosed <think> in thinking
    mode yields an empty answer (logged), never reasoning text parsed as an action."""
    tag = f"{MARK}: s0b"
    p = root / "habitat_llm/planner/roco_planner_comm.py"
    s = p.read_text()
    if tag not in s:
        edits = [
            ("            return self._p2f_full_state(_mode).ingest(events)\n",
             f"            try:  {tag} read the map at message time\n"
             "                _u = self._agents[0].uid\n"
             "                self._p2f_full_state(_mode).observe_descr(self._p2f_descr(self.env_interface.world_graph, _u), self.step_id)\n"
             "            except Exception as _e:  # noqa: BLE001\n"
             "                print(f\"[p2f] map at message time unavailable: {_e!r}\")\n"
             "            return self._p2f_full_state(_mode).ingest(events)\n", 1),
            ("            self._p2f_full = FullBelief.from_env(mode)\n",
             "            self._p2f_full = FullBelief.from_env(mode)\n"
             f"            self._p2f_full.oracle = _os.getenv(\"P2F_ORACLE\") == \"state\"  {tag}\n", 1),
            ("            g = full if full is not None else g\n",
             "            if full is None:  " + tag + " no silent fallback to the private map\n"
             "                raise RuntimeError(\"P2F_ORACLE=state but env_interface.full_world_graph is missing\")\n"
             "            g = full\n", 1),
            ("done={self.check_if_agent_done(llm_response)} cap=",
             "done={self.check_if_agent_done(llm_response) and not locals().get('_p2f_fb')} cap=", 1),
            ("            agent_uid = int(agent_name.split(\"_\")[-1])\n",
             f"            try:  {tag}\n                agent_uid = int(agent_name.split(\"_\")[-1])\n"
             "            except ValueError:\n                print(f\"[p2f] speech event with bad sender skipped: {agent_name[:40]!r}\")\n"
             "                continue\n", 1),
        ]
        for old, new, n in edits:
            assert s.count(old) == n, f"update patch_s0b: {old[:60]!r} x{s.count(old)}"
            s = s.replace(old, new)
        if "import os as _os" not in s.split("def _p2f_full_state")[1].split("def ")[0]:
            s = s.replace("        if not hasattr(self, \"_p2f_full\"):\n            self._p2f_full = FullBelief.from_env(mode)\n",
                          "        import os as _os\n        if not hasattr(self, \"_p2f_full\"):\n"
                          "            self._p2f_full = FullBelief.from_env(mode)\n", 1)
        p.write_text(s)
        print("patched", p)
    p = root / "habitat_llm/llm/openai_chat.py"
    s = p.read_text()
    if tag not in s and f"{MARK}: s0f" not in s:  # s0f/s0g rewrite this line (and drop its marker): already covered
        old = "            if '</think>' in text_response:  # template opened <think> in the prompt\n"
        assert s.count(old) == 1, "update patch_s0b (openai_chat)"
        s = s.replace(old, f"            if '<think>' in text_response:  {tag} unclosed reasoning: no answer\n"
                           "                print(f\"[p2f] thinking unclosed, answer dropped ({len(_raw)} chars)\")\n"
                           "                text_response = ''\n" + old)
        p.write_text(s)
        print("patched", p)


def patch_s0c(root: Path) -> None:
    """Stage 0 follow-up (smoke test, Dec 4): LLawCo caps every planner answer at 250 tokens. Conditions that add text
    to the prompt (advice, EVU, true-state) made Qwen write longer thoughts, so 38-47 answers per 2 episodes were cut off
    before the action: a truncation artifact, not a method effect. P2F_MAX_TOKENS (same for every condition) sets the cap;
    the pilots use 1024. Thinking mode keeps its own +6000."""
    tag = f"{MARK}: s0c"
    p = root / "habitat_llm/llm/openai_chat.py"
    s = p.read_text()
    if tag in s:
        return
    old = 'else dict(temperature=0, max_tokens=params.get("max_tokens", 250), stop=[stop] if stop else None)),'
    assert s.count(old) == 1, "update patch_s0c"
    s = s.replace(old, 'else dict(temperature=0, max_tokens=int(os.getenv("P2F_MAX_TOKENS", params.get("max_tokens", 250))), '
                       'stop=[stop] if stop else None)),  ' + tag)
    p.write_text(s)
    print("patched", p)


def patch_s0d(root: Path) -> None:
    """Thinking-mode check (Dec 4): Qwen3.5-9B with thinking hit the token cap in ~30% of calls with repetition loops
    ("Wait, I need to check ... Okay."). P2F_TOP_K and P2F_PRESENCE_PENALTY add the vendor's recommended thinking
    sampling (Qwen: top_k 20, presence_penalty up to 2 against endless repetition). Both apply ONLY with P2F_THINKING=1
    (presence_penalty sits in the thinking branch; top_k is gated on it). Unset = unchanged."""
    tag = f"{MARK}: s0d"
    p = root / "habitat_llm/llm/openai_chat.py"
    s = p.read_text()
    if tag in s:
        return
    old = '**(dict(temperature=0.6, top_p=0.95, max_tokens=params.get("max_tokens", 250) + 6000) if os.getenv("P2F_THINKING") == "1"'
    assert s.count(old) == 1, "update patch_s0d"
    s = s.replace(old, '**(dict(temperature=0.6, top_p=0.95, max_tokens=params.get("max_tokens", 250) + 6000, '
                       'presence_penalty=float(os.getenv("P2F_PRESENCE_PENALTY", "0"))) if os.getenv("P2F_THINKING") == "1"')
    old = 'extra_body={} if os.getenv("P2F_NO_TEMPLATE_KWARGS") else'
    assert s.count(old) == 1, "update patch_s0d (extra_body)"
    s = s.replace(old, 'extra_body=({"top_k": int(os.environ["P2F_TOP_K"])} if os.getenv("P2F_TOP_K") and os.getenv("P2F_THINKING") == "1" '
                       'else {}) | (  ' + tag + '\n'
                       '                {} if os.getenv("P2F_NO_TEMPLATE_KWARGS") else')
    old = '                {"chat_template_kwargs": {"enable_thinking": os.getenv("P2F_THINKING") == "1"}})\n'
    assert s.count(old) == 1, "update patch_s0d (close)"
    s = s.replace(old, '                {"chat_template_kwargs": {"enable_thinking": os.getenv("P2F_THINKING") == "1"}}))\n')
    p.write_text(s)
    print("patched", p)


def patch_s0e(root: Path) -> None:
    """Review 03: an oracle failure (missing true graph) must fail the episode, not be swallowed by the summary hooks'
    'objects error' handlers (which fall back to an empty object list)."""
    tag = f"{MARK}: s0e"
    p = root / "habitat_llm/planner/roco_planner_comm.py"
    s = p.read_text()
    if tag in s:
        return
    s, n = re.subn(r"(\n( +)except Exception as (_?e):[^\n]*\n)(\2    print\(f\"\[p2f\] (?:full objects error|map at message time))",
                  lambda m: f"{m[1]}{m[2]}    if _os.getenv('P2F_ORACLE'):  {tag}\n{m[2]}        raise\n{m[4]}", s)
    assert n == 3, f"update patch_s0e: {n} handlers"
    p.write_text(s)
    print("patched", p, n)


def patch_s0f(root: Path) -> None:
    """Smoke on the pilot copy (Dec 4), two bugs:
    1. Stale speech re-delivered. When no robot produces a motion (e.g. both Pick[...] fail at once), the runner does
       not step the simulator and hands the planners the SAME observation again, with its speech events; the partner then
       read one message 4 times (Qwen full_t_o, episode 370). Each batch of events now gets a serial number when it is
       attached; a planner skips a batch it has already read (logged '[p2f] stale speech events skipped').
    2. Thinking text leaked into actions/messages. Gemma 4 marks reasoning with <|channel>thought ... <channel|>, which
       the server deletes (skip_special_tokens), so the whole reasoning was taken as the answer. Qwen's template opens
       <think> in the prompt, so a Qwen answer with no '</think>' is unclosed reasoning. Thinking mode now keeps special
       tokens, removes the Gemma channel, and treats an unclosed channel or (Qwen) a missing '</think>' as unclosed
       reasoning: empty answer, logged. Thinking off is unchanged."""
    tag = f"{MARK}: s0f"
    p = root / "habitat_llm/agent/env/environment_interface.py"
    s = p.read_text()
    if tag not in s:
        old = "            batch[\"events\"] = _ev\n            self._p2f_events = []\n"
        assert s.count(old) == 1, "update patch_s0f (env)"
        s = s.replace(old, old + f"            self._p2f_ev_serial = getattr(self, \"_p2f_ev_serial\", 0) + 1  {tag}\n")
        p.write_text(s)
        print("patched", p)
    p = root / "habitat_llm/planner/roco_planner_comm.py"
    s = p.read_text()
    if tag not in s:
        old = "        if \"events\" not in observations:\n            return speech_events\n"
        assert s.count(old) == 1, "update patch_s0f (planner)"
        s = s.replace(old, old +
                      f"        _ser = getattr(self.env_interface, \"_p2f_ev_serial\", None)  {tag} each batch is read once\n"
                      "        if _ser is not None and _ser == getattr(self, \"_p2f_ev_seen\", None):\n"
                      "            print(f\"[p2f] stale speech events skipped step={observations['step']} uid={self.agents[0].uid}\")\n"
                      "            return speech_events\n"
                      "        self._p2f_ev_seen = _ser\n")
        p.write_text(s)
        print("patched", p)
    p = root / "habitat_llm/llm/openai_chat.py"
    s = p.read_text()
    if tag not in s:
        edits = [
            ('                {"chat_template_kwargs": {"enable_thinking": os.getenv("P2F_THINKING") == "1"}}))\n',
             '                {"chat_template_kwargs": {"enable_thinking": os.getenv("P2F_THINKING") == "1"}}) | (\n'
             f'                {{"skip_special_tokens": False}} if os.getenv("P2F_THINKING") == "1" else {{}}))  {tag}\n'),
            ("            text_response = _re.sub(r'<think>.*?</think>', '', _raw, flags=_re.S)\n",
             "            text_response = _re.sub(r'<think>.*?</think>', '', _raw, flags=_re.S)\n"
             f"            text_response = _re.sub(r'<\\|channel>.*?<channel\\|>', '', text_response, flags=_re.S)  {tag} Gemma 4\n"
             "            text_response = _re.sub(r'(<\\|im_end\\|>|<\\|endoftext\\|>|<turn\\|>|<eos>|<end_of_turn>)\\s*$', '', text_response)\n"
             "            _qwen_open = 'qwen' in os.getenv('P2F_MODEL', '').lower() and '</think>' not in _raw\n"),
            ("            if '<think>' in text_response:  # >>> p2f patch: s0b unclosed reasoning: no answer\n",
             f"            if '<think>' in text_response or '<|channel>' in text_response or _qwen_open:  {tag} unclosed: no answer\n"),
        ]
        for old, new in edits:
            assert s.count(old) == 1, f"update patch_s0f (openai_chat): {old[:60]!r} x{s.count(old)}"
            s = s.replace(old, new)
        p.write_text(s)
        print("patched", p)


ORACLE_HINT = ("Note (true-state information): an object you have not found yet is not in your own map, and Pick fails "
               "on it. First Navigate to (or Explore) the furniture or room where it is, then Pick it.")


def patch_s0g(root: Path) -> None:
    """Review 04:
    1. speech: the batch serial travels WITH the batch (observations['events_serial']); pending speech is cleared on
       reset; '<|SEP|>' splits once (a body containing it is no longer dropped, in the talk skill and the reader); every
       event is logged when the simulator emits it ('[p2f] speech sent ... sha= text=') and when a planner reads it
       ('[p2f] speech read uid= ... sha= step='), so the checker compares exact payloads, not trace text;
    2. a talk turn whose answer was dropped (empty) emits NO speech: logged '[p2f] talk turn skipped', the robot Waits;
    3. thinking: an answer cut off by the token limit (even after the reasoning closed) and a Gemma answer that starts
       with the bare 'thought' label are dropped like unclosed reasoning (logged with the reason);
    4. oracle runs (P2F_ORACLE=state): the true rows used for the block are logged right before it ('[p2f] TRUTH BEGIN')
       for the oracle check, and the action-time block ends with ORACLE_HINT (review 04 option B: reach an object
       before Pick)."""
    tag = f"{MARK}: s0g"
    p = root / "habitat_llm/agent/env/environment_interface.py"
    s = p.read_text()
    if tag not in s:
        edits = [
            ("                _speech.append(f\"{_a['source']}<|SEP|>{_a['content']}\")\n",
             "                _speech.append(f\"{_a['source']}<|SEP|>{_a['content']}\")\n"
             f"                import hashlib as _hl  {tag} exact payload log\n"
             "                print(f\"[p2f] speech sent from={_a['source']} sha={_hl.sha1(str(_a['content']).encode()).hexdigest()[:12]} \"\n"
             "                      f\"text={str(_a['content'])!r}\")\n"),
            ("            self._p2f_ev_serial = getattr(self, \"_p2f_ev_serial\", 0) + 1  # >>> p2f patch: s0f\n",
             "            self._p2f_ev_serial = getattr(self, \"_p2f_ev_serial\", 0) + 1  # >>> p2f patch: s0f\n"
             f"            batch[\"events_serial\"] = torch.tensor([self._p2f_ev_serial], dtype=torch.int64)  {tag}\n"),
            ("        if not move_to_next_episode:\n            # We set this variable to reset the environment but stay in the same episode\n",
             f"        self._p2f_events = []  {tag} no speech crosses an episode boundary\n"
             "        if not move_to_next_episode:\n            # We set this variable to reset the environment but stay in the same episode\n"),
        ]
        for old, new in edits:
            assert s.count(old) == 1, f"update patch_s0g (env): {old[:60]!r} x{s.count(old)}"
            s = s.replace(old, new)
        p.write_text(s)
        print("patched", p)
    p = root / "habitat_llm/tools/general/talk_skill.py"
    s = p.read_text()
    if tag not in s:
        old = ("        if TALK_SEP_TOKEN not in input_query or len(input_query.split(TALK_SEP_TOKEN)) != 2:\n"
               "            return None, f\"SEP token {TALK_SEP_TOKEN} is required in query!\"\n"
               "        source, content = input_query.split(TALK_SEP_TOKEN)\n")
        assert s.count(old) == 1, "update patch_s0g (talk skill)"
        s = s.replace(old, f"        if TALK_SEP_TOKEN not in input_query:  {tag} split once: the body may contain the token\n"
                           "            return None, f\"SEP token {TALK_SEP_TOKEN} is required in query!\"\n"
                           "        source, content = input_query.split(TALK_SEP_TOKEN, 1)\n")
        p.write_text(s)
        print("patched", p)
    p = root / "habitat_llm/planner/roco_planner_comm.py"
    s = p.read_text()
    if tag not in s:
        edits = [
            ("        _ser = getattr(self.env_interface, \"_p2f_ev_serial\", None)  # >>> p2f patch: s0f each batch is read once\n",
             f"        _ser = observations.get(\"events_serial\", None) if hasattr(observations, \"get\") else None  {tag} (was {MARK}: s0f)\n"
             "        _ser = int(_ser.reshape(-1)[0]) if _ser is not None else getattr(self.env_interface, \"_p2f_ev_serial\", None)\n"),
            ("            if sep_token not in decoded or len(decoded.split(sep_token)) != 2:  # >>> p2f patch: s0 skip, do not drop the rest\n",
             f"            if sep_token not in decoded:  {tag} split once (was {MARK}: s0 skip, do not drop the rest)\n"),
            ("            agent_name, content = decoded.split(sep_token)\n",
             "            agent_name, content = decoded.split(sep_token, 1)\n"),
            ("            if str(agent_uid) == str(self.agents[0].uid):\n                continue\n",
             "            if str(agent_uid) == str(self.agents[0].uid):\n                continue\n"
             f"            import hashlib as _hl  {tag} exact payload log\n"
             "            print(f\"[p2f] speech read uid={self.agents[0].uid} from={agent_name} \"\n"
             "                  f\"sha={_hl.sha1(content.encode()).hexdigest()[:12]} step={observations['step']}\")\n"),
            ("            self.message_content = self.get_talk_input(message_prompt)[\"llm_response\"]\n"
             "            planner_prompt = self.curr_prompt.replace(self.message_placeholder, self.message_content)\n"
             "            return {\"llm_response\": f\"Thought: I need to talk.\\nTalk[]\"}\n",
             "            self.message_content = self.get_talk_input(message_prompt)[\"llm_response\"]\n"
             "            planner_prompt = self.curr_prompt.replace(self.message_placeholder, self.message_content)\n"
             f"            if not str(self.message_content).strip():  {tag} dropped answer: no speech\n"
             "                print(f\"[p2f] talk turn skipped (empty answer) step={self.step_id} uid={self._agents[0].uid}\")\n"
             "                return {\"llm_response\": \"Thought: I have no message to send.\\nWait[]\"}\n"
             "            return {\"llm_response\": f\"Thought: I need to talk.\\nTalk[]\"}\n"),
            ("        if _os.getenv('P2F_LOG_BLOCKS') == '1':  # >>> p2f patch: s0 audit: the whole block\n"
             "            print('[p2f] BLOCK BEGIN\\n' + block + '\\n[p2f] BLOCK END')\n",
             f"        if _os.getenv('P2F_ORACLE') == 'state':  {tag} option B + truth log for the oracle check\n"
             f"            block = block + '\\n' + {ORACLE_HINT!r}\n"
             "            if _os.getenv('P2F_LOG_BLOCKS') == '1':\n"
             "                print('[p2f] TRUTH BEGIN\\n' + descr + '\\n[p2f] TRUTH END')\n"
             "        if _os.getenv('P2F_LOG_BLOCKS') == '1':  # >>> p2f patch: s0 audit: the whole block\n"
             "            print('[p2f] BLOCK BEGIN\\n' + block + '\\n[p2f] BLOCK END')\n"),
        ]
        for old, new in edits:
            assert s.count(old) == 1, f"update patch_s0g (planner): {old[:60]!r} x{s.count(old)}"
            s = s.replace(old, new)
        p.write_text(s)
        print("patched", p)
    p = root / "habitat_llm/llm/openai_chat.py"
    s = p.read_text()
    if tag not in s:
        edits = [
            ("        if getattr(text_response.choices[0], 'finish_reason', None) == 'length':  # >>> p2f patch: s0 cut-off log\n",
             f"        _p2f_fr = getattr(text_response.choices[0], 'finish_reason', None)  {tag}\n"
             "        if getattr(text_response.choices[0], 'finish_reason', None) == 'length':  # >>> p2f patch: s0 cut-off log\n"),
            ("            if '<think>' in text_response or '<|channel>' in text_response or _qwen_open:  # >>> p2f patch: s0f unclosed: no answer\n"
             "                print(f\"[p2f] thinking unclosed, answer dropped ({len(_raw)} chars)\")\n",
             "            _gemma_bare = 'gemma' in os.getenv('P2F_MODEL', '').lower() and text_response.lstrip().startswith('thought\\n')\n"
             f"            if '<think>' in text_response or '<|channel>' in text_response or _qwen_open or _gemma_bare or _p2f_fr == 'length':  {tag} (was {MARK}: s0f)\n"
             "                print(f\"[p2f] thinking unclosed, answer dropped ({len(_raw)} chars) reason=\"\n"
             "                      f\"{'cut off' if _p2f_fr == 'length' else 'bare thought label' if _gemma_bare else 'unclosed'}\")\n"),
        ]
        for old, new in edits:
            assert s.count(old) == 1, f"update patch_s0g (openai_chat): {old[:60]!r} x{s.count(old)}"
            s = s.replace(old, new)
        p.write_text(s)
        print("patched", p)


def patch_s0h(root: Path) -> None:
    """Stage 4 oracle test (review 09): P2F_ORACLE_HINT=0 leaves ORACLE_HINT off the oracle block (default: on, as in
    s0g). The TRUTH log is unchanged. Only the one s0g line that appends the hint changes."""
    tag = f"{MARK}: s0h"
    p = root / "habitat_llm/planner/roco_planner_comm.py"
    s = p.read_text()
    if tag in s:
        return
    old = f"            block = block + '\\n' + {ORACLE_HINT!r}\n"
    new = (f"            if _os.getenv('P2F_ORACLE_HINT', '1') != '0':  {tag} hint switch\n"
           f"                block = block + '\\n' + {ORACLE_HINT!r}\n")
    assert s.count(old) == 1, f"update patch_s0h: hint line x{s.count(old)}"
    p.write_text(s.replace(old, new))
    print("patched", p)


def patch_s0i(root: Path) -> None:
    """Decoding ablation (Dec 8, review of the pilots): with P2F_SAMPLING=1, temperature (P2F_TEMPERATURE), top_p
    (P2F_TOP_P), top_k (P2F_TOP_K) and presence_penalty (P2F_PRESENCE_PENALTY) are sent the SAME way whether thinking is
    on or off, so thinking and the anti-repetition settings can be varied separately. They are MERGED over the per-mode
    settings (no duplicate keywords). Token limits and the stop sequence still follow the thinking mode as before.
    Without P2F_SAMPLING the request is unchanged."""
    tag = f"{MARK}: s0i"
    p = root / "habitat_llm/llm/openai_chat.py"
    s = p.read_text()
    if tag in s:
        return
    old1 = "                **(dict(temperature=0.6, top_p=0.95, max_tokens=params.get(\"max_tokens\", 250) + 6000,"
    new1 = "                **{**(dict(temperature=0.6, top_p=0.95, max_tokens=params.get(\"max_tokens\", 250) + 6000,"
    old2 = ("                   else dict(temperature=0, max_tokens=int(os.getenv(\"P2F_MAX_TOKENS\", params.get(\"max_tokens\", 250))), stop=[stop] if stop else None)),  # >>> p2f patch: s0c\n")
    new2 = ("                   else dict(temperature=0, max_tokens=int(os.getenv(\"P2F_MAX_TOKENS\", params.get(\"max_tokens\", 250))), stop=[stop] if stop else None)),  # >>> p2f patch: s0c\n"
            "                   **(dict(temperature=float(os.environ[\"P2F_TEMPERATURE\"]), top_p=float(os.environ[\"P2F_TOP_P\"]),"
            " presence_penalty=float(os.getenv(\"P2F_PRESENCE_PENALTY\", \"0\"))) if os.getenv(\"P2F_SAMPLING\") == \"1\" else {})},"
            f"  {tag}\n")
    old3 = "if os.getenv(\"P2F_TOP_K\") and os.getenv(\"P2F_THINKING\") == \"1\" else {}) | (  # >>> p2f patch: s0d\n"
    new3 = (f"if os.getenv(\"P2F_TOP_K\") and (os.getenv(\"P2F_THINKING\") == \"1\" or os.getenv(\"P2F_SAMPLING\") == \"1\") else {{}})"
            f" | (  # >>> p2f patch: s0d; {tag[len(MARK) + 2:]} top_k in both modes\n")
    for o, n in ((old1, new1), (old2, new2), (old3, new3)):
        assert s.count(o) == 1, f"update patch_s0i: {o[:50]!r} x{s.count(o)}"
        s = s.replace(o, n)
    p.write_text(s)
    print("patched", p)

def _checked_patch(path, tag, edits):
    """Apply edits once. Track B tags carry a revision number; an older revision of the same patch fails loudly
    (its edits would otherwise apply a second time or leave stale code): use a fresh copy of the checkout."""
    source = path.read_text()
    if tag in source:
        return
    family = tag.rstrip("0123456789")
    assert family == tag or family not in source, f"{path.name} has an older {family[len(MARK) + 2:]} patch: " \
        "apply Track B to a fresh copy of the s9 checkout"
    for old, new in edits:
        assert source.count(old) == 1, f"{path.name} changed for {tag}: {old[:100]!r} x{source.count(old)}"
        source = source.replace(old, new)
    compile(source, str(path), "exec")
    path.write_text(source)
    print("patched", path)


def patch_s0j(root: Path, p2f_src: str) -> None:
    """Track B scripted partner: generate scripted replies at the entrance to RoCo's existing action pipeline.
    Every inserted branch is inert unless the runner bound Track B for the episode (P2F_SCRIPTED_PARTNER or a
    per-agent model override): _p2f_partner / _p2f_record_action are never set otherwise."""
    tag = f"{MARK}: s0j2"
    _checked_patch(root / "habitat_llm/planner/roco_planner_comm.py", tag, [
        ('        self.parse_speech(observations)\n        self.current_error_buffer = ""\n',
         f'''        self.parse_speech(observations)
        self.current_error_buffer = ""
        _script = self._p2f_script()  {tag}
        _audit = getattr(self, "_p2f_record_action", None)
        if _script:
            # Incoming speech still passes parse_speech. The script answers status questions; no tracker call.
            for _event in self.speech_events_history:
                _script.receive(self.step_id, _event["source"], _event["content"])
            self.speech_events_history.clear()
            if not self.replan_required and self.last_high_level_actions.get(_script.settings.uid, ("",))[0] == "Wait":
                if _script.next_action(self.step_id, self._is_talk_turn(self.step_id))[0] != "Wait[]":
                    self.agents[0].get_tool_from_name("Wait").skill.reset([0])
                    self.replan_required = True
'''),
        ('''        if self.is_done:
            planner_info = {
''', '''        if self.is_done:
            if _audit:
                _audit(self, (None, None, None), "", False)
            planner_info = {
'''),
        ('            _p2f_fb = self._p2f_gate(llm_response, world_graph)',
         '            _p2f_fb = None if _script else self._p2f_gate(llm_response, world_graph)'),
        ('''            self.is_done = (not _p2f_fb and self.check_if_agent_done(llm_response)) or (
                self.replanning_count == self.planner_config.replanning_threshold
            )
''', '''            self.is_done = not _script and (
                (not _p2f_fb and self.check_if_agent_done(llm_response))
                or self.replanning_count == self.planner_config.replanning_threshold
            )
'''),
        ('''                planner_info = {
                    "print": print_str,
''', '''                if _audit:
                    _done = not _p2f_fb and self.check_if_agent_done(llm_response)
                    _audit(self, ("Done" if _done else "Stop", None, None), "", True, bool(_done))
                planner_info = {
                    "print": print_str,
'''),
        ('''        self._p2f_note_results(responses)''', '''        if _audit:
            _uid = self.agents[0].uid
            _act = self.last_high_level_actions.get(_uid, (None, None, None))
            _started = planner_info["replanned"][_uid]
            _audit(self, _act, responses.get(_uid, ""), _started,
                   not _script and _started and not (self._is_talk_turn(self.step_id)
                                                     or self._is_listening_turn(self.step_id)))
        self._p2f_note_results(responses)'''),
        ('''    def replan(
''', f'''    def _p2f_partner_module(self):  {tag}
        import sys as _sys
        if {p2f_src!r} not in _sys.path:
            _sys.path.insert(0, {p2f_src!r})
        from p2f.partnr import partner
        return partner

    def _p2f_script(self):
        script = getattr(self.env_interface, "_p2f_partner", None)
        return script if script and self.agents[0].uid == script.settings.uid else None

    def replan(
'''),
        ('''        Replan a high level action using the LLM/VLM
        """
        if self._is_talk_turn(self.step_id):
''', '''        Replan a high level action using the LLM/VLM
        """
        _script = self._p2f_script()
        if _script:
            _action, self.message_content = _script.next_action(self.step_id, self._is_talk_turn(self.step_id))
            if _action not in ("Wait[]", "Talk[]"):
                world_graph[_script.settings.uid].update(self.env_interface.full_world_graph, False, "gt")
            return {"llm_response": "Thought: Follow the scripted partner policy.\\n" + _action}
        if self._is_talk_turn(self.step_id):
'''),
    ])
    _checked_patch(root / "habitat_llm/evaluation/decentralized_evaluation_runner.py", tag, [
        ('''        # Declare container to store planned low level actions
''', '''        _script = getattr(self.env_interface, "_p2f_partner", None)
        # Declare container to store planned low level actions
'''),
        ('''            all_planners_are_done = this_planner_is_done and all_planners_are_done
''', '''            if _script and planner.agents[0].uid == _script.settings.uid:
                # Keep running planned work after the other robot stops. Let a pending Talk
                # reach env.step before ending the episode, even if the receiver already stopped.
                action = this_planner_low_level_actions.get(_script.settings.uid)
                this_planner_is_done = _script.ready and not (isinstance(action, dict) and action.get("type") == "speech")
            all_planners_are_done = this_planner_is_done and all_planners_are_done
'''),
        ('''    def get_low_level_actions(
''', f'''    def run_instruction(self, instruction=None, output_name=""):  {tag}
        self._p2f_start_episode()
        script = getattr(self.env_interface, "_p2f_partner", None)
        if script and not script.goal:
            # Keep the episode ID in planner_demo's accounting without rolling out or saving a video.
            return {{"task_percent_complete": 0.0, "task_state_success": 0.0, "sim_step_count": 0,
                    "replanning_count": {{0: 0, 1: 0}}, "runtime": 0.0}}
        try:  # record the committed object's final state, even on an interrupted rollout
            return super().run_instruction(instruction, output_name)
        finally:
            if script:
                self.planner[0]._p2f_partner_module().end_episode(self.env_interface, script)

    def _p2f_start_episode(self):
        import os
        scripted = os.getenv("P2F_SCRIPTED_PARTNER")
        if not scripted and not any(os.getenv(f"P2F_{{key}}_AGENT{{uid}}")
                                    for uid in (0, 1) for key in ("MODEL", "BASE_URL")):
            return
        if set(self.planner) != {{0, 1}}:
            raise ValueError("Track B requires two decentralized planners (uids 0 and 1)")
        partner = self.planner[0]._p2f_partner_module()
        settings = partner.Settings.from_env() if scripted else None
        partner.begin_episode(self.env_interface, settings)
        for uid, planner in self.planner.items():
            disabled = settings is not None and uid == settings.uid
            planner.llm.p2f_bind_agent(uid, disabled)
            planner._p2f_record_action = partner.audit_action
            planner._p2f_bind_tracker = partner.bind_tracker
            partner.log_event("audit", uid=uid, llm="disabled" if disabled else "enabled")

    def get_low_level_actions(
'''),
    ])


def patch_s0k(root: Path) -> None:
    """Per-robot model routing. Bind OpenAIChat before its first request; unbound clients send the original
    request parameters (P2F_MODEL / OPENAI_BASE_URL)."""
    tag = f"{MARK}: s0k2"
    _checked_patch(root / "habitat_llm/llm/openai_chat.py", tag, [
        ('''    def generate(
''', f'''    def p2f_bind_agent(self, uid, disabled=False):  {tag}
        self._p2f_uid = uid
        self._p2f_disabled = disabled
        self._p2f_logged_calls = set()
        base = os.getenv(f"P2F_BASE_URL_AGENT{{uid}}")
        if base and base != getattr(self, "_p2f_base_url", None):
            from openai import OpenAI
            self.client = OpenAI(base_url=base, api_key=os.environ["OPENAI_API_KEY"])
        self._p2f_base_url = base
        self._p2f_model = os.getenv(f"P2F_MODEL_AGENT{{uid}}")

    def p2f_log_call(self, kind, model):
        import json
        if kind not in self._p2f_logged_calls or self._p2f_disabled:
            print("[p2f] partner llm " + json.dumps(
                dict(uid=self._p2f_uid, kind=kind, model=model)), flush=True)
            self._p2f_logged_calls.add(kind)
        if self._p2f_disabled:
            raise AssertionError(f"Scripted robot {{self._p2f_uid}} attempted a {{kind}} LLM call")

    def generate(
'''),
        ('''        request_timeout: int = 40,
''', '''        request_timeout: int = 40,
        p2f_call_type: str = "planner",
'''),
        ('''        if os.getenv("OPENAI_BASE_URL"):  # same decoding as Stage 1: greedy, seeded, thinking off
            text_response = self.client.chat.completions.create(
                model=os.getenv("P2F_MODEL", params["model"]), messages=messages,
''', '''        _compatible = getattr(self, "_p2f_base_url", None) or os.getenv("OPENAI_BASE_URL")
        _override = getattr(self, "_p2f_model", None)
        _model = _override or (os.getenv("P2F_MODEL", params["model"]) if _compatible else params["model"])
        if hasattr(self, "_p2f_uid"):
            self.p2f_log_call(p2f_call_type, _model)
        if _compatible:  # same decoding as Stage 1: greedy, seeded, thinking off
            text_response = self.client.chat.completions.create(
                model=_model, messages=messages,
'''),
        ('''            text_response = self.client.chat.completions.create(model=params["model"], messages=messages)
''', '''            text_response = self.client.chat.completions.create(model=_model, messages=messages)
'''),
        ("os.getenv('P2F_MODEL', '').lower() and '</think>'",
         "(_override or os.getenv('P2F_MODEL', '')).lower() and '</think>'"),
        ("os.getenv('P2F_MODEL', '').lower() and text_response",
         "(_override or os.getenv('P2F_MODEL', '')).lower() and text_response"),
    ])
    _checked_patch(root / "habitat_llm/planner/roco_planner_comm.py", tag, [
        ('''            prompt.replace("{eot_tag}{assistant_tag}", ""),
            self.stopword,
''', f'''            prompt.replace("{{eot_tag}}{{assistant_tag}}", ""),
            self.stopword,
            **({{"p2f_call_type": "talk"}} if hasattr(self.llm, "_p2f_uid") else {{}}),  {tag}
'''),
        ('''                self._p2f = SpeechActDialogue.from_env()
''', '''                self._p2f = self._p2f_route_tracker(SpeechActDialogue.from_env())
'''),
        ('''                self._p2f_v5 = CommitmentTracker.from_env("v5gate" if _mode == "v5gate" else "v5")
''', '''                self._p2f_v5 = self._p2f_route_tracker(
                    CommitmentTracker.from_env("v5gate" if _mode == "v5gate" else "v5"))
'''),
        ('''            self._p2f_v5 = CommitmentTracker.from_env(mode if mode in ("check", "v5gate") else "v5")
''', '''            self._p2f_v5 = self._p2f_route_tracker(
                CommitmentTracker.from_env(mode if mode in ("check", "v5gate") else "v5"))
'''),
        ('''            self._p2f_full = FullBelief.from_env(mode)
''', '''            self._p2f_full = self._p2f_route_tracker(FullBelief.from_env(mode))
'''),
        ('''    def get_talk_input(self, prompt):
''', '''    def _p2f_route_tracker(self, tracker):
        bind = getattr(self, "_p2f_bind_tracker", None)
        return bind(self, tracker) if bind else tracker

    def get_talk_input(self, prompt):
'''),
    ])


def patch_s0l(root: Path) -> None:
    """Track B stale skill targets, native execution evidence (navigation targets, releases), and the step hook."""
    tag = f"{MARK}: s0l3"
    _checked_patch(root / "habitat_llm/planner/roco_planner_comm.py", tag, [
        ('''            # Get low level actions and/or responses
            low_level_actions, responses = self.process_high_level_actions(high_level_actions, observations)
''', f'''            if _audit:  {tag} a replan that changes the action drops an interrupted NAVIGATION's cached target
                # Upstream keeps it (set_target returns early while target_is_set), so a message that arrives
                # mid-Navigate[a] followed by Navigate[b] would still walk to a. Navigation only (Navigate,
                # Explore): an interrupted Pick/Place/Rearrange may already have changed the world, so it keeps
                # upstream behaviour. Applied to both robots in every Track B arm; not applied without Track B, so
                # earlier arms stay byte-identical.
                _agent = self.agents[0]
                _previous = self.last_high_level_actions.get(_agent.uid, (None, None, None))
                if _previous[0] in ("Navigate", "Explore") and _previous[:2] != high_level_actions[_agent.uid][:2]:
                    _skill = getattr(_agent.get_tool_from_name(_previous[0]), "skill", None)
                    if getattr(_skill, "target_is_set", False):
                        print(f"[p2f] stale-reset uid={{_agent.uid}} step={{self.step_id}} action={{_previous[0]}}")
                        _skill.reset([0])
            # Get low level actions and/or responses
            low_level_actions, responses = self.process_high_level_actions(high_level_actions, observations)
'''),
    ])
    _checked_patch(root / "habitat_llm/evaluation/evaluation_runner.py", tag, [
        ('''                obs, reward, done, info = self.env_interface.step(low_level_actions)
''', f'''                obs, reward, done, info = self.env_interface.step(low_level_actions)
                _audit = getattr(self.env_interface, "_p2f_track_b", None)  {tag}
                if _audit:
                    _audit.after_step()
'''),
    ])
    _checked_patch(root / "habitat_llm/tools/motor_skills/nav/oracle_nav_skill.py", tag, [
        ('''        self.target_handle = entity.sim_handle
''', f'''        self.target_handle = entity.sim_handle
        self._p2f_target_name = entity.name  {tag}
'''),
        ('''        obj_targ_pos = np.array(self.target_pos)
''', '''        audit = getattr(self.env, "_p2f_track_b", None)
        if audit:
            audit.nav_targets[self.agent_uid] = self._p2f_target_name
        obj_targ_pos = np.array(self.target_pos)
'''),
    ])
    _checked_patch(root / "habitat_llm/tools/motor_skills/place/oracle_place_skill.py", tag, [
        ('''        self.grasp_mgr.snap_rigid_obj.rotation = target_rot
''', f'''        self.grasp_mgr.snap_rigid_obj.rotation = target_rot
        audit = getattr(self.env, "_p2f_track_b", None)  {tag}
        if audit:
            audit.issue_place(self.agent_uid, self.place_entity, self.spatial_relation)
'''),
    ])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--s0":  # Stage 0 extras on an already patched SEPARATE checkout
        patch_s0(Path(sys.argv[2]), sys.argv[3])
        patch_oracle_s0(Path(sys.argv[2]))
        patch_s0b(Path(sys.argv[2]))
        patch_s0c(Path(sys.argv[2]))
        patch_s0d(Path(sys.argv[2]))
        patch_s0e(Path(sys.argv[2]))
        patch_s0f(Path(sys.argv[2]))
        patch_s0g(Path(sys.argv[2]))
        patch_s0h(Path(sys.argv[2]))
        patch_s0i(Path(sys.argv[2]))
        patch_s0j(Path(sys.argv[2]), sys.argv[3])
        patch_s0k(Path(sys.argv[2]))
        patch_s0l(Path(sys.argv[2]))
        sys.exit(0)
    root, p2f_src = Path(sys.argv[1]), sys.argv[2]
    patch_dialogue(root, p2f_src)
    patch_openai_chat(root)
    patch_reset(root)
    patch_bookkeeping(root)
    patch_v5(root, p2f_src)
    patch_v5_oracle(root)
    patch_full(root, p2f_src)
