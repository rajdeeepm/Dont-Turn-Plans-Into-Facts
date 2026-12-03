# Status (Dec 3, 2026)

## Deadlines
Presentation **Dec 7** (15 minutes) · Report **Dec 16** (ACL format, 11 pages max without references)

## Done
Simulator study, 29-model panel, natural wording, thinking (300 episodes), tracker, EnactToM, PARTNR-Dialog, first human
check, corrected report and slides.

## Next, in order
1. **Thinking on, advice-only control** (both models), then all 1,540 test episodes. Most important missing test. It may
   strengthen or weaken our top claim. Report it either way. Needs one GPU.
2. **Full method on the robots** (`07_FULL_ROBOT_PLAN.md`): code ready, runs wait for free GPUs.
3. **Label 296 real messages** (two people, ids `m001`-`m296`). Rajdeep shares the page.
4. **Check 100 failure labels** by hand (blind). Rajdeep shares the page. Scoring script not written yet.
5. **Team writes Division of Work** and checks the AI-use statement (red text in the report).
6. **A teammate checks the report's main numbers** against `results/verified_numbers.md`.
7. **Graders need repo access.** The repo is private and the report links to it.

## Not started or not ready
- `paper/arr2027` and `paper/icml2027` still contain old claims. Do not submit or quote them.
- Undecided: conference venue, paid models.
- **Running since Dec 3:** the thinking-on test (`06_THINKING_TEST_PLAN.md`) on dl23 GPUs 4-7, `scripts/think_full.sh`.

## Keep this guide true
When a result changes: update `check_claims.py` if needed, rerun it, then edit `02_RESULTS.md` and this file.
