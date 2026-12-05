Independent read-only review #7, NARROW. Do not edit files. Context: your review 06 (`docs/roadmap/reviews/review_06_raw.txt`,
end of file). The pilots were stopped on your verdict. The fix is `git diff 196eb31 HEAD -- src/p2f/partnr/full_belief.py
tests/test_roadmap_bugs.py` (tracker full-10). Run the tests and your own probes.
Questions: (1) Are both review-06 bugs fixed (same table with the room missing; search already true plus an unrelated
sighting)? (2) Does the diff introduce any new false "done" or "already", or hide a plan that should be pending?
(3) Re-check the whole completion logic (`summary()` loop, `_moved`, `_mask_unmoved`, `observed_done`) one last time.
Classify every remaining issue as BLOCKING only if it can make the block show "Already done" for a plan the robot has
not seen fulfilled, or drop a still-open plan from the pending list, in situations PARTNR maps actually produce (rows
look like `obj: furniture_N in room_N`, `obj: held by agent_N` / `held by your partner`, or `unknown`; objects move only
by Pick then Place). Everything else (wording, who acted, theoretical rows) is a KNOWN LIMIT.
Output: Fixed?, Blocking (each with a concrete input sequence), Known limits, Verdict (one line: may the pilots restart
on this commit?). Be brief.
