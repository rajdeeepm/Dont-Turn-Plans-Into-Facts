# What we tried, what broke, what we decided

## Timeline (2026)
- **Nov 2:** proposal submitted. An earlier idea (curriculum learning) was dropped.
- **Nov 16-18:** built simulator, scenarios, layer, baselines. Method frozen as **v4** using dev data only. Dev fixes: softer
  wording for reports, "don't wait idly", and tracking what the agent holds.
- **Nov 18-20:** main test grid; advice-only and true-state controls; second scoring; 29-model panel; thinking runs;
  natural wording; trained tracker; SimToM; cost.
- **Nov 19:** a wording fix for partner questions (`ours_v5`) failed on dev and was not used on test.
- **Nov 19:** EnactToM finished: no effect. Plans are rare in its messages.
- **Nov 19-22:** PARTNR-Dialog rebuilt. Two invalid runs, then the final rerun (below).
- **Nov 20:** snapshot merged into Nick's repo (PR 1). It is old; use this repo.
- **Nov 24-30:** decision-time checks (v5.0, v5.1, v5.2) on PARTNR dev episodes. No version beat plain history.
- **Nov 25:** first human check finished (kappa 0.98).
- **Nov 30-Dec 1:** PARTNR test follow-up on 4 models. No gain.
- **Dec 2-3:** audit found overstated claims. Report and slides corrected. This guide written.

## Bugs that made results invalid (fixed)
1. **PARTNR episode order:** default shuffling gave each method different episodes. Fixed order now.
2. **PARTNR memory leak:** partner plans carried over between episodes. This caused the false "+6".
3. **PARTNR crashes:** bookkeeping errors stopped episodes. Made non-fatal. Everything was rerun.
4. **Reruns are not copies:** vLLM's greedy output can change with batching. Crash-only reruns were dropped; 0 of 6 matched.
5. **v5.0:** treated rooms, "items" and search plans as objects to move. **v5.1:** missed plurals ("bees" vs `toy_bee_1`).
   v5.2 fixed both, but nobody has fully audited it for false alarms.
6. **Natural messages:** on Dec 2 we wrongly thought log labels showed the reader, so we dropped repeats. The labels are the
   speakers, and repeats are real (both robots can say the same thing). Dec 3: restored all 7,953 messages and fixed the
   earlier messages shown for 66 of 296 items. Item ids, messages, speakers and saved labels did not change.
   Use `m001`-`m296`; ignore old `n...` labels.
7. **Recognition analysis:** included dev items until Dec 2.
8. **Public LLawCo code:** the talk prompt does not include the partner's newest message (the queue is emptied once, then
   read again as "Empty."). In 153 of 1,199 plain episodes both robots' first messages are word for word the same.
   This affects every method equally; we have not changed it.
9. **Robot version of our layer (v4):** it never updated from what the robot saw, kept one label per message, told robots
   to ask after talking had ended, and ran with thinking off. It was a simplified method, not the full one.

## Decisions and why
- **Report both scorings**, because the conclusion changes.
- **Keep PARTNR in the report**, because hiding a loss would mislead.
- **Stop building decision-time checks**, after three versions without a gain.
- **Labeling format (Dec 3, Nick's request):** objects and places can be listed with semicolons; every object goes with every
  place. Moves have an optional From field, which is not in the main agreement score. Earlier labels read the same way
  (`scripts/natural_labels.py`).
- **Use this repo as the official one** for class (suggested; team to confirm).

## Who did what
Planned roles are in the proposal. **Team members must write what they actually did.** An AI assistant (Claude Code,
directed by Rajdeep) wrote most of the code, ran and analyzed most experiments, and drafted the report and slides.
Haebin and Wonje labeled 50 items each. Nick built a separate simulator whose ideas shaped the second scoring, the
true-state condition and the advice-only control.
