Independent read-only review #6, NARROW and fast. Do not edit files. Context: your review `docs/roadmap/reviews/review_05.md`.
Pilots are already running on commit 196eb31 (tracker full-9). The ONLY change since review 05 that affects what the
robots see is `git diff e02c46d 196eb31 -- src/p2f/partnr/full_belief.py tests/test_roadmap_bugs.py`.
Questions: (1) Does full-9 correctly fix the full-8 completion bugs you listed (leave-and-return; return to the exact
baseline row; pending while away; 'both' with one already there; 'all' reopening; a switch between two matching targets)?
(2) Does full-9 introduce any NEW wrong "Already done" (a plan shown as a fact) or a plan wrongly hidden from the
pending list? Give a concrete input sequence for each bug you find. (3) Verdict, one line: are the running full_t /
full_t_o arms valid as development pilots, or must they be stopped? Ignore checker issues (handled separately).
Output: Fixes, New bugs, Verdict. Be brief.
