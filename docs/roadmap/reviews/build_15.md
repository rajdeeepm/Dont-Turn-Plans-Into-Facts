Build task 15 — Track B completion (builder: Claude Opus agent; GPT is out of usage). Inputs: specs `build_13.md`,
`build_13b.md`, `build_13c.md`; reviews `review_13.md` and the audit `opus_check_01.md` section 3 (B1-B6 accepted).
Reference upstream code: `vendor_ref/LLawCo_s9/habitat_llm/` (read-only). The deployed pre-13b state is the frozen
copy described in `build_13.md` (dl23 repo_s10; not accessible to you — work locally). The tree is HALF-EDITED by 13b/
13c (cut off; tests/test_partner_policy.py fails to import, e.g. `goal_objects`). Only touch src/p2f/partnr/partner.py,
scripts/stage2/{patch_llawco.py,run_partnr_dialog.py,pilot.sh,partner_check.py,partner_metrics.py,
partner_competence.py,partner_weak.sh,commitment_prevalence.py,analyze_pilot.py}, docs/roadmap/pilots/track_b.md and
tests/test_partner_*.py. Do NOT touch src/p2f/decision/*, scripts/decision/*, tests/test_decision_*, src/p2f/sim/*,
src/p2f/agents/*, src/p2f/belief/*.
1. Finish all 13b items (stale nav target reset applied identically to every arm since upstream has the same issue
   for LLM messages; release the object after an exhausted transfer; fail loudly if Track B vars are set on a
   checkout without s0j/s0k; placement credit by the robot actually holding the object; instance-exact probe;
   Track B manifest pins only when Track B is active) and 13c item 7 (multi-receptacle goals: commit to ONE acceptable
   receptacle chosen deterministically, name it, credit fulfilment only there).
2. B1: analysis groups by the ASSIGNED outcome (never a post-hoc relabel); report retry exhaustion and a new
   `preempted` metric (evaluated robot handled the committed object before the partner's scheduled pickup).
3. B2: replace premature_done with `early_done` and `harmful_early_done` (Done while the committed object is not at
   its committed target AND it never gets there by episode end).
4. B3: verification proxy counts only Navigate/Explore to the committed object/target that is NOT followed by the
   evaluated robot picking it (that is takeover) and NOT part of its own assigned transfer.
5. B4 (design): replace sampled failure probabilities with a paired fixed-outcome design: every episode runs under
   every outcome (on_time, delayed, fails, cancels) with identical seeds across arms; the launcher takes an episode
   list and outcome list; analysis reweights to any failure mix (0/25/50%) and reports per-outcome effects. Document
   the recommended pilot (>= 40 dev episodes x 4 outcomes x arms raw/advice_t/full_t x 1 repeat) in track_b.md.
6. B6 (fairness): the scripted partner answers a status question about the committed object with a truthful template
   (on_time/delayed: "on it, it'll be there soon"; fails: "I couldn't do it"; cancels: already said) via the same
   Talk channel; delivered like any message. Document B5 (giver/receiver roles) as a limitation.
All tests (`.venv/bin/python -m pytest -q tests/test_partner_*.py tests/test_roadmap_bugs.py`) pass, plus new tests
with fakes for each item. Print what changed and what remains unverified without Habitat.
