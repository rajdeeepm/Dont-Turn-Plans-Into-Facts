Independent read-only review #8: a FINAL yes/no gate. Do not edit files. Context: your review 07
(`docs/roadmap/reviews/review_07.md`). Fix: `git diff 2fb0f44 HEAD -- src/p2f/partnr/full_belief.py tests/test_roadmap_bugs.py`
(full-11). Pytest may fail to make temp files in your sandbox; set TMPDIR inside the repo if needed, or reason from code.
Fixed in full-11: (a) 'all' stays done after an unmoved match turns up at the target; (b) 'dining-room table' matched any
table; (c) another matching object already at the target dropped an open 'the cup' plan from pending (now: a plan seen
at the target but never seen moved stays in the pending list, with its note).
Classified by us as KNOWN LIMITS (not blocking), with reasons; say if you disagree with any, and why it matters for the
pilot comparison: (d) stale baseline: the object really was moved, out of view, before the promise; the block says done:
the world state shown is true, only the timing/attribution is wrong. (e) A search after the robot explored the room
without finding the object leaves pending by design and is shown on its own line "Searched, not found". (f) A search
target already in the kitchen moved to another kitchen surface: the search is satisfied in the world. (g) kind=other
("I'll tell you when ..."): rare; the world state shown is true.
Gate criterion: BLOCKING = the block shows a world state the robot has not observed as true, or drops a plan whose target
state is not true without saying so on another line, in maps PARTNR produces. Answer: (1) are (a)-(c) correctly fixed
without new blocking bugs? (2) agree with (d)-(g) as limits? (3) Verdict, one word GO or NO-GO for restarting all pilot
arms on this commit, plus at most 3 lines. Do not hunt for further theoretical cases beyond the criterion.
