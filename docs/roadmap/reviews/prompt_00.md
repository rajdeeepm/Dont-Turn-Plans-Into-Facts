You are an independent reviewer (read-only) for a research project. Read `docs/roadmap/roadmap.txt` (the user's research
roadmap), `docs/handoff/08_ROADMAP_EXECUTION.md` (the execution plan written by the agent doing the work), AGENTS.md and
docs/handoff/02_RESULTS.md. Relevant code: src/p2f/partnr/full_belief.py, src/p2f/partnr/commitments.py,
scripts/stage2/patch_llawco.py, scripts/stage2/run_partnr_dialog.py, scripts/stage2/analyze_full.py, and the original
LLawCo planner `docs/roadmap/upstream_roco_planner_comm.py`.

Tasks:
1. Independently verify each claim in the "Claims in the roadmap, checked Dec 4" table against the code (cite file:line).
   Say if any verification is wrong or incomplete.
2. Check that the execution plan follows the roadmap faithfully and in the right order. List anything in the roadmap's
   Stage 0 that the plan misses, gets wrong, or orders badly.
3. Check the proposed split policy (final untouched test = 303 `val` episodes in scenes outside `val_mini`) for leakage or
   flaws. Note: `val_mini` is a subset of `val` (all 369 instructions appear in `val`).
4. For each Stage 0 fix, name the most likely way it could be implemented wrongly or could bias the comparison, and the
   test that would catch it.
Be concrete and brief. Output markdown with sections: Verified, Problems (ranked by severity), Missing, Suggested tests.
Do not modify any files.
