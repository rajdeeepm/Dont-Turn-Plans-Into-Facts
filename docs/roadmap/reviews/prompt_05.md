Independent read-only review #5. Context: `docs/roadmap/roadmap.txt`, `docs/handoff/08_ROADMAP_EXECUTION.md`, your reviews
`docs/roadmap/reviews/review_00.md`-`review_04.md`, `docs/roadmap/pilot_plan.md`. New since review 04:
- Fixes for review 04: `scripts/stage2/patch_llawco.py` (`patch_s0g`, `ORACLE_HINT`; s0b/s0f/s0g idempotence),
  `scripts/stage2/s0_check.py` (`exact()`), `scripts/stage2/s0_oracle_check.py` (`exact_truth()`, own-result lookup),
  `scripts/stage2/pilot.sh` + `s0_smoke.sh` (explicit P2F_THINKING), `scripts/stage2/format_counts.sh`. Tests: `tests/`.
  Patched LLawCo files of the final copy `LLawCo_s5`: `docs/roadmap/llawco_s0/` (planner, openai_chat,
  environment_interface, talk_skill; `evaluation_runner_UNPATCHED.py` for the runner loop).
- Tracker full-8 (`src/p2f/partnr/full_belief.py`, `commitments.py`): a manual spot-check of s4 blocks found the tracker
  itself turning a plan into a fact (first sighting already at the target -> "Already done"). Now a move is done only if
  the object was seen elsewhere first; otherwise "seen at the target, never seen moved there". Tests updated/added.
- Evidence: `docs/roadmap/stage0_audit.md` (sections "Review 04 fixes ..." and below), `docs/roadmap/smoke/s4_*.txt`,
  and the final checks on `repo_s5`/`LLawCo_s5` (commit e02c46d): `docs/roadmap/smoke/s5_*.txt`.
Tasks: (1) For each review-04 point: fixed / partly / not, with evidence (you may run tests or local probes; do not edit
files). (2) Is full-8 correct and does it create new false "done" or false "pending" cases (think of objects that move
off and back, quantities, held objects, oracle runs where the true graph is read at message time)? (3) Is the exact
delivery check sound (hash collisions aside): can a lost, duplicated or altered message, or a message to a stopped
robot, pass or be mis-classified? (4) Stage 0 exit and the thinking format gate on the s5 evidence: met or not, and
exactly what is missing. (5) Verdict: may Pilot A off + Pilot B (with option B) start on repo_s5/LLawCo_s5, and Pilot A
on? Name anything that must be fixed first versus things to report as known limits. Output: Review-04 points, full-8,
Checkers, Gates, Verdict. Be concrete and brief.
