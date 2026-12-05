Build task (you may edit files; do not commit). Context: your review `docs/roadmap/reviews/review_05.md`.
The pilots are now RUNNING on frozen copies (`repo_s6`/`LLawCo_s6` on dl23: tracker full-9, commit 196eb31; the LLawCo
patches are unchanged from LLawCo_s5). So nothing may change the LLawCo patches (`scripts/stage2/patch_llawco.py`) or
`src/`. Your job: make the CHECKERS sound, so they can be run after the fact on the pilot logs, which contain exactly the
log lines the s5 smoke logs contain (`[p2f] speech sent/read`, `delivered`, `stop`, `ingest`, `TRUTH`/`BLOCK`, thinking
drop lines, saved prompts and traces).
Edit only: `scripts/stage2/s0_check.py`, `scripts/stage2/s0_oracle_check.py`, a new `scripts/stage2/think_check.py`,
and tests under `tests/` (use `.venv/bin/python -m pytest -q`; all tests must pass).
1. Delivery (`exact()`): fix every gap you listed in review 05 that the existing logs allow fixing: pair each send with its
   read by order and step (not just sha), so a duplicate read of an identical message cannot hide a lost one; an active
   receiver with no later `delivered` marker but a later plan of any kind must still read it; a stopped receiver's
   missing read is reported (counted, not failed) and a post-stop read that appears in any later prompt fails; match the
   exact `Step s, role:""text""` line count in EVERY saved prompt of the receiver after the read, not only the last talk
   prompt, and flag the same text at any other step; tracker ingest compares the full text if the log line has it, else
   say in output that only 60 chars are compared. If something cannot be checked from the logs, print it as UNCHECKED.
2. Oracle: scope pending checks to one episode; a duplicate object row with different locations fails; a block with no
   paired TRUTH fails; the comma-suffix match only accepts the exact `", TRUE location (oracle)"` suffix; a Place result
   must match the target or the location the simulator reports for that object next (no blanket "floor_"/"held by").
3. `think_check.py <results dir>`: per model x arm, from run.log files: thinking calls, answer cut-offs and drops by
   reason and by call type (action vs talk), and a leak scan of every logged answer/action/message for reasoning text
   (Gemma without channel markers, e.g. 'thought\r\n', planning prose before 'Thought:', 'Thinking Process', '<think>',
   '<|channel>'); report rates against the 5% gate per arm. Print offending examples.
Keep it simple and readable; short docstrings. At the end print a summary of what changed and what remains unchecked.
