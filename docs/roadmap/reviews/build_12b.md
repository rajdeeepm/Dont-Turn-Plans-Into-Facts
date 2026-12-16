Build task 12b (you may edit files; do NOT commit; no LLM servers). Fix the Track A benchmark per your review
`docs/roadmap/reviews/review_12.md` (read it first; the findings are accepted). Another build (task 13) may be running:
do not touch `scripts/stage2/*`, `src/p2f/partnr/*`, `tests/test_partner_*`.

Fix all five result-changing findings, with these DESIGN DECISIONS (mine, apply them):
1. World/partner rules: A only picks the committed object from its assigned source (never from the target or B's
   hand); once B has delivered it, A's remaining schedule for that object is dropped (A notices, says nothing). Fix L3
   continuation so a too-early handoff attempt waits/retries when the handoff can still become feasible. Make macro
   controllers and free-form primitives obey identical rules (pickup location, inspection cost): `look` and arriving
   in a room reveal the same thing at the same cost; define "inspection" once and use it in both places.
2. Objective/prompt: the planner prompt states the real objective (team goal satisfied by the deadline; Agent A may
   keep working after you stop; cost = steps + duplicate work + failure loss), identically for all conditions. Replace
   `premature_done` with two metrics: `early_done` (B stopped while the contested goal was unmet at that moment) and
   `harmful_early_done` (... and the team goal was unmet at the deadline).
3. Classifier: classify B's FIRST CONTESTED-RELEVANT decision, not its first action: own-task actions (including a
   `look`/`goto` needed for B's own object, and L3 handoff steps after A delivered) do not count as verify/take_over.
   `ask` = a message that asks about the contested object/transfer (keyword + object match, with or without `?`);
   A answers only such questions. Unit-test each example in the review.
4. Act-type information: remove the reliability-grid shortcut. Every instance's system prompt carries the SAME
   track-record paragraph listing the partner's reliability for EACH message type in that cell (e.g. "When Agent A
   reports something as done it is right N in 10 times; when it says it will do something it does it on time about
   M in 4 times; when it predicts ... "), so the act type is never revealed by the numbers and every condition has the
   same knowledge; the agent's task is to map the message to the right category. Keep timing differences between
   intentions and predictions ONLY if the message wording states them (e.g. prediction: "should be there in a few
   minutes"); otherwise use the same start round for both. Document the outcome law per act in one table in the README.
   Sensitivity pairs then differ only in wording/act (same layout, costs, draw); report how many remain per act pair.
5. Prediction ceiling: extend the estimate schema to what the evaluator needs (e.g. `contested_done_now`,
   `p_done_by_deadline`, `expected_done_round`), and make `true_pred` feed the TRUE values through the SAME evaluator.
   Add a test that `true_pred` has zero expected regret on every dev instance (if not, the evaluator is too weak; fix it).
6. Pilot slice: add `--stratified N` that samples dev instances balanced over act type x reliability x verify cost x
   level x competing work, with all pair members kept together; make it the README's pilot command.
7. Reconsider the cost table so `take_over` is not optimal by default: report the reference-action distribution after
   the fixes; if one macro exceeds ~35%, adjust ONE documented parameter (e.g. duplicate cost) on dev ONLY by this
   distribution criterion (never by LLM results) and say what you changed.
Regenerate dev/test instances, the stub table, re-run your exact replay check (solver = World replay for all macros),
all tests must pass (`.venv/bin/python -m pytest -q`). Print: what changed, new counts, reference-action distribution,
stub table, replay-check result, anything still open.
