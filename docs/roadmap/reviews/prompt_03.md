Independent read-only review #3. Context: `docs/roadmap/roadmap.txt`, `docs/handoff/08_ROADMAP_EXECUTION.md`, your reviews
`docs/roadmap/reviews/review_00.md`-`review_02.md`. New since review 02:
- Fixes for review 02 (belief full-6 -> full-7 in `src/p2f/partnr/full_belief.py`, `commitments.py`; `patch_s0b`, `patch_s0c`,
  `patch_s0d` in `scripts/stage2/patch_llawco.py`; strict checks in `run_partnr_dialog.py`, `s0_check.py`; `analyze_pilot.py`).
  Resulting LLawCo files: `docs/roadmap/llawco_s0/` (the pilot checkout LLawCo_s2). Tests: `tests/`.
- Stage 0 exit evidence: `docs/roadmap/stage0_audit.md` and the delivery checker outputs `docs/roadmap/smoke/s0_check_*.txt`
  (2 dev episodes x 7 conditions x 2 models, all passed).
- Revised `docs/roadmap/pilot_plan.md`.
Tasks: (1) For each review-02 point: fixed / partly / not, with evidence (snippets with `PYTHONPATH=src .venv/bin/python`;
do not edit files). (2) Is the Stage 0 exit criterion now met (roadmap Stage 0 exit + your earlier conditions)? If not,
exactly what is missing. (3) Are the decoding changes (answer cap 1024 for every condition; Qwen thinking top_k 20 +
presence penalty 1.5, Gemma unchanged) acceptable for the pilots, and how must they be reported? (4) Verdict: may the
thinking-OFF pilot (Pilot A off + Pilot B) start now on repo_s2/LLawCo_s2, and the thinking-ON pilot once the running
thinking format check shows <5% cut-offs and no reasoning text parsed as actions? Output: Fixed?, Stage 0 exit, Decoding,
Verdict. Be concrete and brief.
