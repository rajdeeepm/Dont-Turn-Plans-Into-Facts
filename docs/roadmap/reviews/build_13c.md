Build task 13c (edit files; do NOT commit; cannot run Habitat). Your build 13b (`docs/roadmap/reviews/build_13b.md`,
fixing `review_13.md`) was CUT OFF by a usage limit mid-way: the working tree holds partial edits and the partner
tests currently fail to import (e.g. tests expect `goal_objects` in `src/p2f/partnr/partner.py`). The deployed state
before 13b is build 13 (no commit). Finish all six 13b items consistently, then:
7. Eligibility (new, from the dl23 smoke test): both smoke episodes were skipped (`no_eligible_unsatisfied_transfer`).
   On p2f_dev only 136/328 episodes have an is_on_top/is_inside goal with exactly one receptacle handle; most goals
   accept any of 2-5 receptacles (e.g. any shelf). Allow multi-receptacle goals: the partner commits to ONE acceptable
   receptacle chosen deterministically (episode id + seed), names it in its message, places it there, and the checker
   counts the commitment fulfilled only for that receptacle (goal satisfaction still uses Habitat's predicate).
   Keep number==1 and one object handle. Log the chosen target and the number of acceptable receptacles.
Do not touch src/p2f/decision/*, scripts/decision/*, tests/test_decision_*. All tests must pass
(`.venv/bin/python -m pytest -q`). Print what changed per item and what remains unverified.
