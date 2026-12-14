Build task 13b (edit files; do NOT commit; cannot run Habitat). Fix Track B per your review
`docs/roadmap/reviews/review_13.md` (findings accepted). Do not touch src/p2f/decision/*, scripts/decision/*,
tests/test_decision_*.
1. Mid-navigation replan with a stale skill target: determine whether this also happens today when an LLM message
   arrives mid-Navigate (upstream behaviour, all arms equally) or only through our scripted cancellation. If ours
   introduces it, fix it (e.g. deliver the cancellation the same way LLM messages are delivered, or reset the native
   skill when the high-level target changes — only if upstream would otherwise misbehave identically for LLM messages,
   apply the fix to both so arms stay comparable; document the choice). Make the verification audit count the target
   the skill actually executes, not only the logged command.
2. Exhausted transfer after a successful Pick: the scripted robot must not keep the object. Release it (Place it back
   at its source, or on the nearest receptacle, via the normal skills) before idling, log it, and have the checker/
   metrics treat the run as `fails` fidelity-wise.
3. Fail loudly when Track B variables are set but the checkout lacks s0j/s0k markers (driver checks the patched files
   before launching any episode).
4. Placement credit: credit a robot only when IT was holding the committed object at the Place (use grasp
   observations / held-object log lines), not by command name + target state.
5. Weak-partner probe: keep instance ids; a commitment is fulfilled only by placing THAT instance on THAT target;
   competence credits only goal-satisfying placements of goal instances.
6. Resume: Track B pins added only when P2F_SCRIPTED_PARTNER or a per-agent override is set (an inherited
   P2F_PARTNER_OUTCOME alone adds nothing); document that old folders must be resumed with their original checkout.
Tests for each (fakes), `.venv/bin/python -m pytest -q` passes. Print what changed and what remains unverified.
