# Executing the research roadmap (started Dec 4, 2026)

Source: `docs/roadmap/P2F_Research_Deep_Dive_and_Roadmap.pdf` (Rajdeep, Dec 3). The course project is finished; this is
the work for the paper. Each step is checked by an independent reviewer (GPT 6.2 Sol, high effort, through the Codex CLI,
read-only); its reviews are saved in `docs/roadmap/reviews/`.

## Claims in the roadmap, checked Dec 4
| Claim | Checked how | Result |
|---|---|---|
| LLawCo reads its message queue twice; the talk prompt gets "Empty." | upstream `roco_planner_comm.py` lines 491-508 | **True.** Known since Dec 2, documented, not fixed |
| Our summary never reaches talk/listen turns | upstream `replan()` returns at lines 453/457 before the prompt hook | **True** |
| Six FullBelief bugs (quantity, instance id, search place, unknown "OBSERVED", guess retracts plan, completion not kept) | `tests/test_roadmap_bugs.py` against the Dec 3 code | **All six reproduce.** Bug 3 was intended behaviour (an old test asserts it); we agree it is wrong |
| 20,000-step episodes counted as "stopped early" | `max_episode_steps: 20000`; 17 Dec 3 episodes end at 20k steps | **True** |

## Episode splits from now on (PARTNR `val`, 1,000 episodes in 12 scenes)
- **Final test, untouched:** the 303 `val` episodes in the 6 scenes that are not in `val_mini`. Nobody looks at them until
  the method and plan are frozen (roadmap P4).
- **Development:** `val` episodes in `val_mini` scenes but not in `val_mini` (328), plus `val_mini` 150-249 and 350-368.
- **Archived, never tuned on:** `val_mini` 0-149 (old test) and 250-349 (Dec 3 negative result).

## Progress log
- **Dec 4, 00:00-00:40.** Claims checked (table above). Belief tracker full-2 -> full-5: the six bugs plus 12 more cases
  found by the reviewer, each a test (`tests/test_roadmap_bugs.py`, 81 tests pass). Separate checkout `LLawCo_s0` patched
  by `patch_llawco.py --s0` (queue read once, talk hook, negative evidence, logs); the running Dec 3 jobs are untouched.
  Splits built (`data/partnr_splits.json`). Reviews: `docs/roadmap/reviews/review_00.md` (plan), `review_01.md` (code).
  Review 01 found the checkout was still importing the OLD p2f code: fixed (the planner now imports `repo_s0/src`, and each
  run logs the file it imported). First smoke test discarded for that reason; second smoke test running on dl21.
- **Stage 1 started early** (it only reads Dec 3 logs): `docs/roadmap/stage1_forensics.md`. Main finding so far: on Qwen the
  advice ("go and check, or do it yourself") produces navigation loops; labels reduce them; plain history rarely has them.

- **Dec 4, ~00:45.** Stopped the Dec 3 robot runs on val_mini 0-149 (dl23 GPUs 4-7): they used the old setup with the
  message bug, so they cannot answer any roadmap question. Partial outputs in `stage2/results_full_first150` are not
  analyzed or reported. dl23 GPUs 4-7 are free for roadmap work.

- **Dec 4, ~00:50.** Review 02 (`docs/roadmap/reviews/review_02.md`): fixes only partial, pilots not yet allowed. All its
  points fixed (belief full-6, `patch_s0b`, strict checks; 87 tests). New isolated copies `repo_s1` + `LLawCo_s1` so the
  running checks are untouched. Final smoke test (7 conditions incl. the oracle ones, strict delivery check) running on
  dl23 GPUs 6-7; thinking-format check (older s0 code) on dl23 GPUs 4-5; s0 smoke on dl21 (must end before noon).

- Dec 4, 11:30: smoke on the pilot copy `repo_s2` found a stale-speech re-delivery bug (simulator side, every
  condition), Gemma/Qwen thinking text leaking into actions and messages, and an oracle-arm design problem (names of
  objects the robot has not found). Fixes in `patch_s0f`; new copy `repo_s3`/`LLawCo_s3`; both checks re-running.
  Details: `docs/roadmap/stage0_audit.md`. Pilots still on hold.

- Dec 4, evening: s3 checks passed (thinking leaks gone, cut-offs <5%). Review 04 (GPT 6.2 Sol) still held all
  pilots: exact payload checks, delivery edge cases, dropped answers, oracle option B. Done in `patch_s0g` + exact
  checkers; s4 checks pass. Manual spot-check found the tracker marking a plan done when the object had simply always
  been at the target: fixed in full-8. Final checks on `repo_s5`/`LLawCo_s5` running; then review 05.

## Stage 0: trustworthy infrastructure (in progress)
Every fix applies to **every condition**, including plain history, so earlier numbers are not comparable to new ones.
1. Message delivery: read the queue once per step and give the same events to the action prompt, the talk prompt and the
   belief tracker. Controlled test: a message sent at step k appears in both prompts of the receiver.
2. Belief information during negotiation: the same block (or advice / EVU text) is added to the talk prompt for the
   method conditions, so the method can shape who does what.
3. Fix the six bugs, each with a regression test (`tests/test_roadmap_bugs.py`):
   instance ids kept; quantities ("both", "all", numbers) need that many matching objects at the target; a search with a
   place is done only when the object is seen in that place; "unknown" is never labelled observed; only a correction or a
   newer act of the same kind replaces an act (a guess does not cancel a plan); completion is stored once seen and kept
   separate from where the object is now.
4. Logging: parser exceptions, empty parses, LLM answers cut off by the token limit (`finish_reason == "length"`), answers
   with no usable action, world-graph exceptions swallowed by `patch_bookkeeping`. All counted per episode.
5. Pinning: each run writes a manifest (LLawCo commit + diff hash, our git commit, vLLM version, model revision, config,
   episode ids and scene ids, seeds).
6. Termination reasons: success / both agents Done / replanning cap / 20,000-step cap / crash / timeout, read from the
   episode, not guessed from counters.
Exit: tests pass; a controlled 2-episode run shows every message delivered to both prompts; logs show the new counters.

## Stage 1: forensics (next)
Copy full traces of the 17 model-episode pairs (8 + 2 where plain won twice and ours lost twice, 7 the other way) and a
random sample of others; build a per-decision trace table (roadmap schema); find the first decision where the paired runs
differ; label failure causes. Human validation of the labels is a team task.

## Stage 2: oracle ladder, Stage 3: thinking-on pilot, Stages 4-5
As in the roadmap. Stage 3 starts with a format check of thinking-mode answers, and separates thinking from the sampling
and token-limit changes where the server allows it. Pilot: 30 development episodes x 2 models x 4 conditions x 2 runs.
- **Dec 5, 10:53: review 05 = hold all pilots** (`reviews/review_05.md`). Decision (to stop the fix-and-check loop, with
  the user's go-ahead for execution): fix what changes the method's behaviour before the pilots, check the rest after the
  fact on the pilot logs.
  - Before: tracker full-9 (`done` needs the object seen off the target first, a second matching table is not a move;
    `already` recomputed, so leave-and-return works; `all` reopens on a new match). 104 tests pass. Commit 196eb31.
  - After (logs already hold what is needed): delivery/oracle checker gaps and a per-arm thinking-format check
    (`reviews/build_06.md`, being built by GPT 6.2 Sol). An arm that fails the thinking gate on the pilot data is
    reported as failing, not scored.
  - Known limits, reported: actor attribution (a move seen done does not say who did it); `full_t_o` samples the true graph
    only at message/replan time; repeated Pick on unseen objects in oracle arms.
- **Dec 5, 11:00: pilots started** on `repo_s6`/`LLawCo_s6` (only `full_belief.py` differs from `repo_s5`; LLawCo_s6 =
  LLawCo_s5 with the p2f path changed, verified by diff), dl23 GPUs 4-7: Pilot A off + Pilot B (12 arms incl. run 2,
  GPUs 6/7), Pilot A on (8 arms, GPUs 4/5). Every arm confirmed loading full-9 from repo_s6.
- **Dec 5, ~12:40: s6 pilots stopped** (user's call) after review 06 found two tracker false completions in full-9;
  partial outputs kept as `stage2/ABORTED_pilot_s6_*`, never used. full-10 (review 06 cases) -> review 07 found three more
  real ones (`all` latched; 'dining-room' dropped; another match at the target dropped an open plan) -> full-11.
  Review 08 (gate: a block may not show a world state the robot has not seen, nor silently drop a plan whose target is
  not true): **GO**. Known limits (agreed): stale-baseline timing/attribution; 'searched, not found' leaves pending on its
  own line; a search satisfied by a move within the room; kind=other ("I'll tell you when ...").
- **Dec 5, 13:02: pilots restarted** on `repo_s7`/`LLawCo_s7` (commit de70cfb, full-11; only `full_belief.py` differs
  from repo_s6, checksums match the commit; LLawCo_s7 = LLawCo_s6 with the p2f path changed), all 20 arms, fresh
  folders `stage2/pilot_s7_{off,on}`. Verified: all four manifests pin de70cfb + LLawCo_s7; thinking 0/1 as planned
  (Qwen thinking top_k 20, presence 1.5); every arm loads full-11 from repo_s7.
- **Dec 5: Pilot A off + Pilot B finished** (19:47 Gemma, 20:30 Qwen; 0 infrastructure failures of 60 runs per arm).
  Tables: `roadmap/pilots/pilot_off_tables.md` (PILOT, 30 dev episodes, 3 scenes). Qwen: every added block hurts,
  including true locations only (`state_o` -18.3 [-30.0, -6.7]; `full_t` -20.0 [-31.7, -10.0]); 10-repeat loops 28% ->
  50%. Gemma: no clear difference in any arm (+1.7 to +3.3). Reading fixed in `pilot_plan.md`: on robots the bottleneck
  is how the planner acts, not belief accuracy (Qwen); to be checked by reading episodes.
- After-the-fact checks on these logs (GPT-built checkers, commit 5edd769): **delivery OK** for every arm and episode,
  both models. Oracle: every block row equals the true-graph row logged with it (0 row mismatches); 26 move-check
  lines flag a placed object whose TRUE location is not the Place target (floor, or a neighbouring table, e.g. a vase
  placed on chair_10 that the true graph puts on table_21): the simulator's ground truth, shown correctly; the strict
  checker counts it. Outputs in `roadmap/pilots/`.
- **Dec 5: Pilot A on finished** (23:24 Qwen, 23:46 Gemma; 0 infrastructure failures). Delivery check OK, both models.
  Tables + on/off interaction: `roadmap/pilots/pilot_on_tables.md`; thinking gate: `roadmap/pilots/think_on.txt`.
  - **Thinking gate.** Qwen: cut-offs 1.4-3.7% per arm (pass). Gemma: 4.5-11.5%, over 5% in 7 of 8 arms (FAIL: its
    reasoning loops, e.g. "Wait, I'll just wait." repeated, until the token cap) -> Gemma thinking-on arms are reported
    as failing the gate, not scored. Leak scan: 668 of 680 hits are false positives (the simulator's "WARNING: cannot
    get None in graph ..." state line before "Thought:", and the planner's "can not be parsed" retry text); the other 12
    are all Qwen `evu_t`/`evu2_t` (the EVU prompt's own "Thought: ESTIMATE ..." text in tools or messages, a known
    limit of that arm). No reasoning-channel leak in any arm.
  - **Qwen (passes the gate):** thinking removes the harm. full_t - raw: off -20.0 [-31.7, -10.0], on +1.7 [-5.0, +8.3],
    interaction +21.7 [+10.0, +35.0]; advice_t +16.7 [+3.3, +31.7]; evu_t +15.0 [+3.3, +30.0]. 10-repeat loops in full_t:
    55% off, 5% on. With thinking on, no arm differs clearly from plain history. Reported as one decoding-configuration
    change (sampling, token limit and stop rules change with thinking), PILOT, 30 dev episodes.
- **Dec 6: review 09** (`reviews/review_09.md`) on the pilots: readings mostly supported, with corrections now adopted:
  the Qwen OFF penalty is real in all scenes and both repeats, but the oracle result does NOT establish that the
  bottleneck is action selection (prompt length, salient rows and the approach hint are confounded); say the ON
  interaction means the OFF penalty "was no longer evident" under the ON configuration; Qwen `evu_t` ON fails the format
  gate (visible EVU text in 4 tool calls and 2 messages) and Gemma ON fails the cut-off gate: both kept as diagnostics,
  not scored. Full vs advice: -1.7 [-13.3, +10.0] OFF, +3.3 [-3.3, +11.7] ON (no label claim). To audit: 34 graph-update
  skips in Qwen `state_o` episode 409 (without it: -17.2). Next, in order: (1) first-divergence audit of paired Qwen
  trajectories (no GPU); (2) Stage 4 oracle test: true vs layout-matched masked rows x approach hint on/off + fresh plain
  (Qwen OFF, 300 runs, ~6 GPU-h); (3) Stage 5 typed vs untyped under the same cost-aware policy (360 runs).
- **Dec 7: loop audit** over all pilot runs (`roadmap/pilots/qwen_failure_reading.md`): added blocks cause Qwen
  failing-action and repeat loops (0 with plain history, 4-8 per arm), not more waiting on plans.
- **Dec 7, 16:56: Stage 4 oracle test started** (review 09 step 2; code reviewed in review 10, its two bugs fixed:
  checker suffixes, runner guard). Frozen copy `repo_s8`/`LLawCo_s8` (commit 32dc360; differs from s7 only in the Stage 4
  switches). Qwen3.5-9B, thinking off, p2f_dev positions 2-31: raw3/raw4, state{3,4}_o (true + hint), _o_n (true, no
  hint), _o_m (withheld + hint), _o_m_n (withheld, no hint); 300 runs on GPUs 4-7 (`pilots_s8.sh`, out
  `stage2/pilot_s8_off`). First blocks checked by eye: all four block variants render as intended.
- **Dec 7: Stage 4 oracle test finished** (16:59-19:29; 0 infrastructure failures in 300 runs). `roadmap/pilots/pilot_s8_tables.md`
  (arms renamed for analysis via symlinks in `stage2/view_s8`: true_o = state{3,4}_o, truenh_o = _o_n, mask_o = _o_m,
  masknh_o = _o_m_n). Qwen3.5-9B, thinking off, 30 dev episodes x 2 runs. Success: plain 85.0; true + hint 75.0 (-10.0
  [-21.7, +1.7]); true, no hint 73.3 (-11.7 [-23.3, -1.7]); withheld + hint 68.3 (-16.7 [-25.0, -8.3]); withheld, no
  hint 73.3 (-11.7 [-21.7, -3.3]). True minus withheld: +6.7 [-8.3, +21.7] with hint, +0.0 [-15.0, +15.0] without.
  No hint minus hint: -1.7 [-16.7, +13.3] (true), +5.0 [-5.0, +15.0] (withheld). 10-repeat loops: plain 23%, true 30-35%,
  withheld 63-68%. Reading (PILOT): the harm does not depend on the locations being true or on the hint: a block of
  object rows by itself lowers Qwen's success, and true locations add no measurable benefit. Checks: delivery OK; masked
  rows hide every location (0 leaks in ~32,000 rows); true rows match the true graph (0 row mismatches); 30 move flags
  are the known placement quirk (19 from one episode re-placing a vase that the true graph puts on table_21).
- **Dec 8: literature audit** (`reports/Novelty audit speech act agents.md`, notes in `research_notes/`). Test set settled:
  `p2f_test` (303 episodes, 6 scenes never used) is the only untouched PARTNR test set; AGENTS.md updated.
- **Dec 8, 14:39: decoding ablation started** (the pasted Dec 8 plan, experiment 1). Qwen's model card recommends
  temperature 0.7 / top_p 0.8 / top_k 20 / presence penalty 1.5 for non-thinking; our thinking-off runs were greedy.
  `patch_s0i` (P2F_SAMPLING) sends the same sampling settings with thinking on or off (review 11: one manifest bug,
  fixed). Frozen copy `repo_s9`/`LLawCo_s9` (commit 2b28531). Temperature 0.7, top_p 0.8, top_k 20 everywhere;
  A = thinking off + presence 0, B = off + 1.5 (model-card setting), C = on + 0, D = on + 1.5. Arms raw, full_t,
  state_o_m_n (withheld rows, no hint), 2 runs each, p2f_dev positions 2-31: 720 runs on GPUs 4-7 (`pilots_s9.sh`,
  out `stage2/pilot_s9_{A,B,C,D}`). Checked: request built correctly in all four configs; manifests record the settings;
  the server applies presence_penalty (same seed, greedy: output changes when it is set).
