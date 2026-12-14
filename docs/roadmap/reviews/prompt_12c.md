Review task (READ-ONLY; no file edits). QUICK bug review of Track A after builds 12b and 12c
(`docs/roadmap/reviews/build_12b.md`, `build_12c.md`, your `review_12.md`; code `src/p2f/decision/*`,
`scripts/decision/*`, `tests/test_decision_*`, `data/decision/*`, README there). Report ONLY issues that would make an
LLM pilot on dev wrong or misleading (file:line, scenario, consequence). Specifically: (1) are all review_12 findings
fixed; (2) did 12c's new mechanisms (B's 1-2 own transfers, tight deadlines, duplicate cost 8, failure loss 27, A's
status replies) introduce any inconsistency between what the PROMPT tells the agent (objective, costs, deadline,
track record, what asking returns) and what the solver/World actually charge; (3) can the agent see enough to act
optimally in principle (e.g. is the deadline/round count and its own workload stated)? (4) any leakage of the hidden
outcome, act labels to untyped conditions, or test data; (5) `--stratified` slice covers all conditions with pairs
intact. End with GO / must-fix list.
