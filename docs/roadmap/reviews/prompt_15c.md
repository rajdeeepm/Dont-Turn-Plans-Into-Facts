Review task (READ-ONLY; no file edits). FINAL quick check of Track B after the fixes for `docs/roadmap/reviews/review_15b.md`
(open items #3 question matching, reply composed at send time, #4 resume/grid coverage, #5 crash scoring incl.
scripts/stage2/episode_log.py, #6 handling time = first grasp, #8 verification only on arrival). For each say FIXED /
NOT FIXED (file:line). Report ONLY new issues that would make a robot run wrong, crash, hang, or be mis-measured; do not
re-litigate design decisions already taken (nav-only reset, named-target early_done, replies only about the committed
instance). Also confirm episode_log.py output is unchanged for non-crashed episodes. End with GO for a dl23 smoke test /
must-fix list.
