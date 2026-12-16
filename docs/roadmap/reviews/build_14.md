Build task 14 — Track A redesign (builder: Claude Opus agent; GPT is out of usage). Inputs: the audit
`docs/roadmap/reviews/opus_check_01.md` (all Track A findings A1-A7 accepted), GPT reviews `review_12.md`,
`review_12c.md`, specs `build_12*.md`. The tree is HALF-EDITED by build 12d/12e (cut off; e.g. `solver.py:72` calls
`macro()` without `verify_at`; 24/50 decision tests fail). Do not touch: scripts/stage2/*, src/p2f/partnr/*,
tests/test_partner_*, annotations/*. Old course-project behaviour must stay byte-identical (any new rendering behind
a flag used only by Track A; `observe()` default path unchanged — verify against `git show HEAD:src/p2f/sim/observe.py`).

GOAL: a benchmark where (i) the reference is the true optimum, (ii) shallow surface cues cannot solve it, and
(iii) over-reliance on message labels can LOSE as easily as it can win.

1. Finish 12d's coherent items (closed containers and turn order stated in the prompt; status questions answered
   with timing; anti-waiting wording removed identically from typed and untyped summaries for Track A; `--cover-strata`).
2. Optimal reference over PRIMITIVE policies (fixes A1/A6): replace the macro-class optimum with an exact expected-cost
   DP over B's primitive actions, where B's information state = the set of hidden outcomes consistent with its
   observations so far (plus world state). Deterministic world given the outcome; memoize. If the full action set is
   too large, restrict to the actions relevant to the contested object, B's own transfers, inspection, ask, wait and
   done, and document the restriction (it must include "own work, then look, then decide"). Keep the old macro
   solver only as a descriptive tool.
3. Primary metric = EXPECTED REALIZED COST: run the agent once under EACH outcome with positive probability (same
   instance, same seeds) and weight by the outcome probabilities; regret = that minus the DP optimum. The first-action
   classifier stays only as a descriptive behaviour label (not used for regret).
4. Anti-shortcut design (A2-A5):
   - Track-record cells must include orderings where intentions are MORE reliable than reports and predictions more
     than intentions (e.g. a partner who is careless about checking but keeps plans), so act type alone never
     determines the action; the same paragraph format is shown to every condition.
   - Cross-act invariance pairs (different act, same optimum) at least as many as sensitivity pairs.
   - Message wording: per act, >= 6 paraphrase families including indirect forms where the act is not signalled by
     tense keywords (report: "the cup's taken care of", "cup is sorted, it's in the cabinet"; intention: "cup is on
     my list, cabinet", "leave the cup to me"; prediction: "the cup should turn up in the cabinet") and a few
     deliberately misleading surface forms (a report containing "will", an intention in present tense). Remove the
     unique "(my pickup window ...)" suffix; timing, when it matters, is stated in natural wording in all acts.
   - The evaluator must not read the TRUE act label (A5): it uses only the estimate fields, for both typed_pred and
     untyped_pred; `true_pred` gets the true estimate values.
   - Remove act-correlated penalties built into costs (A4) unless they are a stated rule known to the agent.
5. Pre-stated discrimination criteria, checked on DEV with stubs and NO LLM; report before/after:
   C1-C4 as in build_12c (each primitive-policy class optimal in >=10%; every constant policy mean regret >= 1.5 with a
   cell >= 3; reliable-partner cells penalise takeover and verification; >= 20 sensitivity pairs per act contrast);
   C5: shallow-cue baselines (your own versions of the audit's `scratchpad/opus/cues.py` lookups: act keyword x
   inspection sentence; + track-record rate; 8-feature lookup with leave-one-pair-out fitting) have mean regret >=
   60% of the best constant stub's; C6: an "act-label oracle" policy that maps the TRUE act to the action that is
   optimal on average for that act (ignoring the track-record table) has mean regret >= 1.5 — i.e. labels alone lose.
   Tune only scenario/cost parameters, on dev, by these criteria; never by LLM results; document every change.
6. Regenerate dev and test with the frozen parameters (do not inspect test results). Independent check: re-derive the
   DP optimum by brute-force enumeration of primitive action sequences on >= 20 small dev instances.
All tests pass (`.venv/bin/python -m pytest -q`). Write a short report at the end of `src/p2f/decision/README.md`
(design, criteria table, cue-baseline table, reference-action distribution) and print it.
