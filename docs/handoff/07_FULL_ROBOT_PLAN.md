# Full method on the robots: plan written before any results (Dec 3, 2026)

**Question:** does the full layer help in PARTNR-Dialog, where the simplified version (v4) did not?

## What is different from v4
Several acts per message; plans and requests clear when the robot sees them done; a fresh summary at every decision that is
not kept in the growing prompt; messages shown unchanged; no "ask" advice (talking ends early).
Code: `src/p2f/partnr/full_belief.py`, `patch_full` in `scripts/stage2/patch_llawco.py`.

## Not the same as the simulator
Two language-model robots both use the method. A move with no stated place cannot be confirmed by sight. The robot's map can
be out of date. Name matching can be wrong. The public talk prompt leaves out the partner's newest message (unchanged here).

## Runs
- Models: Qwen3.5-9B, Gemma-4-12B (the two main simulator models, not chosen by robot results). Thinking off first.
- Methods: plain, full, advice without labels, EVU. **Two runs of each**, because reruns can move a model by 8 points.
- Episodes 350-368: check for bugs only (not scored). Episodes **250-349: the scored set**, not used to tune any version.
  Then 0-149, reported separately (used before for other versions).
- Changes after the bug check: only fixes to broken code, written down here. Nothing changes after scored runs start.

## Numbers
- Main: full minus plain, success, both models together. Runs averaged per episode; 95% range from a bootstrap over episodes,
  within model. Second: full minus advice. Third: full minus EVU. All reported, per model too.
- WIN or LOSS only if the range excludes zero. Also: ran out of budget, stopped early, crashes, prompt size.
- With 100 episodes per model, only large effects (about 8+ points) can be seen. "No clear difference" is not "no effect".
- If it helps, next: thinking on, and giving the method to one robot only (`P2F_ONLY_AGENT`). Thinking on needs its answer
  format checked first.

## Bug check, Dec 3 (episodes 350-368; success numbers were not looked at)
No crashes in 152 episodes; a summary was shown at every decision. One bug fixed (full-2): acts naming no specific object
were shown as "look for none in kitchen". They are now left out, as in the simulator. Known and **not** changed: the message
reader sometimes turns "I'll find the kettle; you check the kitchen" into "kettle -> kitchen".

## Running note, Dec 3, 2:05 PM (scored success not looked at)
To finish sooner, a second worker per model runs the same code, model and settings on free GPUs 4 and 6, taking chunks from
the end (`robot_full_rep.py`). If both workers ran a chunk, the first worker's copy counts. Nothing about the method changed.

## Result, Dec 3, 10:30 PM (`results/robot_full.md`)
LOSS against plain: -7.0 [-12.5, -1.5]. Full tables in that file. 1 of 1,600 episodes did not finish (Qwen advice, one
process hit the 4-hour limit); it counts as a failure, as planned. Checked after scoring: many Qwen EVU answers had no
usable action. Nothing was changed or rerun.
