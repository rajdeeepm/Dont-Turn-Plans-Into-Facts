You are an independent, read-only reviewer. Context: `docs/roadmap/roadmap.txt` (user's roadmap), `docs/handoff/08_ROADMAP_EXECUTION.md`
(plan), and your previous review `docs/roadmap/reviews/review_00.md`. The agent has now implemented Stage 0 code. Review it:

1. `src/p2f/partnr/full_belief.py` (VERSION full-4) + `tests/test_roadmap_bugs.py`, `tests/test_full_belief.py`: did it fix the
   problems from review_00 correctly? Try to break it with new cases (write and run small Python snippets with
   `PYTHONPATH=src .venv/bin/python -c ...`; do not edit repo files). In particular: the 'phone' vs 'cellphone_0' naming
   (refers_to in commitments.py), plural/quantity handling, place ids, the replacement rule, persistence, negative evidence.
2. `scripts/stage2/patch_llawco.py` function `patch_s0` and the resulting patched files `docs/roadmap/llawco_s0/roco_planner_comm.py`,
   `docs/roadmap/llawco_s0/openai_chat.py` (the live LLawCo planner after all patches). Check: the queue is read once and the
   same text reaches both prompts in EVERY condition; the talk hook only fires for method conditions with P2F_TALK_HOOK=1 and
   cannot change plain history; nothing else changes behaviour for plain history; stop-reason and cut-off logging is right.
3. `scripts/stage2/run_partnr_dialog.py` (manifest/pinning, episode-id check, `_t` conditions), `scripts/stage2/make_splits.py`
   and `data/partnr_splits.json`, `scripts/stage2/episode_log.py` (termination reasons, counters).
4. Anything in roadmap Stage 0 still missing before the Stage 0 exit criterion can be claimed.
Output markdown: Verified, Bugs (ranked, with file:line and a failing example), Missing, Verdict (is Stage 0 ready for a
2-episode smoke test? for a pilot?). Be concrete and brief. Do not modify files.
