Independent read-only review #4. Context: `docs/roadmap/roadmap.txt`, `docs/handoff/08_ROADMAP_EXECUTION.md`, your reviews
`docs/roadmap/reviews/review_00.md`-`review_03.md`. New since review 03:
- The smoke + thinking format check you asked for ran on the pilot copy `repo_s2`/`LLawCo_s2` at cap 1024. Findings and
  fixes: `docs/roadmap/stage0_audit.md`, section "Pilot-code smoke". Summary: (a) a simulator-side re-delivery of stale
  speech events when no robot moves (fixed: `patch_s0f`, env + planner); (b) thinking text leaked into actions and
  messages (Gemma 4 `<|channel>` tokens deleted by the server; Qwen answers without `</think>`) (fixed: `patch_s0f`,
  openai_chat); (c) the delivery checker now counts every received copy; the oracle checker accepts the location the
  simulator reports after a Place (a placed object can fall).
- Code: `scripts/stage2/patch_llawco.py` (`patch_s0f`), `scripts/stage2/s0_check.py`, `scripts/stage2/s0_oracle_check.py`,
  `scripts/stage2/run_partnr_dialog.py` (manifest pins `environment_interface.py`). Resulting LLawCo files of the new pilot
  copy `LLawCo_s3`: `docs/roadmap/llawco_s0/` (roco_planner_comm.py, openai_chat.py, environment_interface.py).
- Re-run on `repo_s3`/`LLawCo_s3` (commit e38bdd4): `docs/roadmap/smoke/s3_*.txt` (delivery, oracle, format numbers);
  summary in `docs/roadmap/stage0_audit.md`, section "Pilot-code re-run". The thinking run led to two more checker
  changes (empty messages counted; blank-line messages matched by prefix; `tests/test_s0_check.py`). Is that sound, or
  does it hide a real delivery fault? Should empty messages after a dropped answer be sent at all?
- Open design problem (audit, "Oracle-arm design problem"): the true-state block names objects the robot has not found,
  and Qwen robots then call Pick[obj] on an object missing from their own map, again and again. Options:
  A. keep as is and report it; B. add one line to every oracle block ("an object you have not found yet must be reached
  first: go to its furniture before Pick"); C. give oracle robots the true world graph as their own map (perfect
  perception rung; larger LLawCo change); D. something else.
Tasks: (1) Are fixes (a)-(c) correct and complete? Check `patch_s0f` against the LLawCo flow (runner skips env.step when
there are no low-level actions; `parse_observations` attaches events; `parse_speech` reads them); any remaining path by
which a message can be delivered twice or lost, or reasoning reach an action or a message? (2) From the s3 evidence: is
Stage 0 closed for the thinking-OFF pilots? Is the thinking-ON format check passed (<5% cut-offs per model/arm, no
reasoning parsed as action or message, unclosed reasoning handled)? (3) Oracle arm: which option, and what does it change
in how `state_o` / `full_t_o` are read in `docs/roadmap/pilot_plan.md`? (4) Verdict: may Pilot A off + Pilot B start on
repo_s3/LLawCo_s3 now (with which oracle option), and Pilot A on? Output: Fixes, Evidence, Oracle arm, Verdict. Be
concrete and brief. Do not edit files.
