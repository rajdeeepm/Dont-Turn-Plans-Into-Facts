Build task 12d (edit files; do NOT commit; no LLM). Fix Track A per `docs/roadmap/reviews/review_12c.md` (accepted).
Do not touch scripts/stage2/*, src/p2f/partnr/*, tests/test_partner_*. Decisions (mine):
1. Verification: the `verify` macro inspects the CHEAPEST INFORMATIVE location (contested source or target, whichever
   resolves the state at lower cost; both if needed), then repairs only if needed. The classifier counts an inspection
   of either location as `verify` (not takeover). Regenerate references (solver stays exact within the enlarged class).
2. Observation parity: every condition must get the same information. Make the observation TEXT state everything the
   structured `seen` contains (e.g. "You put the toy car on the work desk. On the work desk: book, toy car."), for own
   and others' placements/opens/looks, so plain history and EVU see what the memory conditions see. Add a test that for
   every Observation, each object in `seen` is named in `text`. Then check the OLD simulator path: if this text change
   would alter the old course-project conditions, do NOT change old behaviour — put the fuller text behind a flag that
   only Track A uses, and report whether the old simulator ever had seen-vs-text mismatches that touch the contested
   object (old bases keep B's own room separate from the contested rooms; confirm or refute on the old dev+test sets
   without running any LLM, and report counts).
3. Prompt states the rules that matter: which receptacles are closed containers (need open), turn order (B acts, then
   A, each round), what a status question returns and that answering costs A its turn (if it does — or make answering
   free for A; pick the simpler consistent rule and document it), and the exact round numbers.
4. Status questions: any question that mentions the contested object (or "your task"/"what you said") gets a reply;
   A's reply is truthful about its plan INCLUDING timing ("I'll have it there by round r"); if answering delays A, the
   reply accounts for it. Remove the anti-waiting wording from both guidance summaries' Track A use (or make it
   conditional on the deadline) — identically for typed and untyped.
5. Slices: keep `--stratified 12` as SMOKE; add `--cover-strata` that returns the smallest pair-intact slice covering
   all populated joint strata (~106) for the PILOT; README updated.
Re-run exact replay check and all tests. Print changes, new reference distribution, C1-C4 table, stub table.
