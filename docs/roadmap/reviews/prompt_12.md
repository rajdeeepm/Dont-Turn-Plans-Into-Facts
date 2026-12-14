Review task (READ-ONLY; do not edit files). Bug review of the Track A commitment-decision benchmark just built from
`docs/roadmap/reviews/build_12.md`: `src/p2f/decision/*`, `scripts/decision/*`, `data/decision/*`,
`tests/test_decision_*`, `outputs/decision/stub_dev.md`. Goal: find BUGS or design artefacts that would make the
results wrong or misleading, before any LLM runs. Be concrete (file:line, failing input, consequence). Skip style.

Check specifically:
1. Solver correctness: for every dev instance, does the solver's expected cost of its optimal macro policy equal the
   probability-weighted realized cost of executing that policy in `World` across all outcomes (exact, not sampled)?
   Write and run a throwaway script under /tmp to verify; report any mismatch.
2. Reference-decision artefacts: `take_over` is the reference in ~38% of instances and `always_take_over` has low
   regret in many cells (e.g. p=0.9 high-verify L1/L2 regret 0). Is that a genuine consequence of the stated costs, or a
   bug (e.g. failure loss counted twice, duplicate cost not charged, partner completion after B's done ignored,
   verification charged extra steps that takeover avoids although takeover must also walk there)? At p=1.0, does
   relying ever lose for a reason other than a real deadline/handoff constraint?
3. Leakage: can any condition's prompt reveal the hidden outcome, the act-type label to untyped conditions, or the
   reliability beyond the one track-record sentence shared by all? Is the track-record sentence identical across
   conditions? Do `typed_pred` and `untyped_pred` differ ONLY in the representation (same template, tokens, evaluator)?
4. Pairs: do sensitivity/invariance/reliability pairs really differ only in the stated factor (layout, costs, outcome
   draw, paraphrase family)? Are invariance pairs trivially decided (e.g. all by extreme costs)?
5. Split hygiene: dev/test bases disjoint from each other and from the old simulator's bases; `--split test` refused
   without `--confirm-test`; generation deterministic.
6. Metrics: first-macro classifier rules on realistic LLM behaviours (e.g. B goes to the target room for its own task
   — is that misread as `verify`?), premature done, duplicate work.
End with a short verdict: OK to run LLM pilots on dev / must-fix list (only result-changing items).
