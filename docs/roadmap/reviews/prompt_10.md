Independent read-only review #10: QUICK CODE CHECK ONLY. Do not edit files. Do not re-review the design or earlier
work. The user's instruction: if there are no bugs or errors in this code, the run goes ahead.
Change under review: `git diff 4826ddf 694a0eb` (Stage 4 oracle test from your review 09, step 2). It adds:
(1) `patch_s0h` in `scripts/stage2/patch_llawco.py`: P2F_ORACLE_HINT=0 drops the approach hint from the oracle block
(applied to the patched planner `docs/roadmap/llawco_s0/roco_planner_comm.py` line ~624 by `--s0`);
(2) `src/p2f/partnr/full_belief.py` state mode: P2F_ORACLE_MASK=1 keeps the same object rows and layout but writes
"withheld" once per word of each location;
(3) `scripts/stage2/run_partnr_dialog.py`: suffixes `_m` (mask) and `_n` (no hint) set those env vars; arm names
raw3/raw4/state3/state4. Planned arms (Qwen3.5-9B, thinking off, p2f_dev positions 2-31, 2 repeats as separate names):
raw3, raw4, state3_o, state4_o, state3_o_n, state4_o_n, state3_o_m, state4_o_m, state3_o_m_n, state4_o_m_n
(300 runs), on a new frozen copy repo_s8 + LLawCo_s8 = LLawCo_s7 re-patched with `--s0` (s0..s0g are no-ops, s0h applies,
path rewritten to repo_s8).
Check ONLY for bugs: does each arm get exactly the intended env vars and block text? Does anything else change for
existing arms (raw, full_t, state_o...) or for the TRUTH log / checkers? Is patch_s0h idempotent and safe if applied
twice? Any way an `_m` arm leaks true locations (block, hint, talk-time block, logs read by the model)? Any crash risk?
Run the tests (set TMPDIR inside the repo if needed). Output: Bugs (each with file:line and a concrete failure), or
"No bugs: GO". Be brief.
