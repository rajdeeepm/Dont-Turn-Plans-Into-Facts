# Stage 0 exit evidence (Dec 4, 2026)

## Controlled smoke test (`results_s1_smoke`, dl23, 2 dev episodes x 7 conditions x 2 models; not scored)
- **Delivery: OK on both models** (`s0_check.py`, saved as `stage2/results_s1_smoke/<model>/s0_check.txt`): every message a
  robot sent (confirmed by the simulator) appears exactly once in the partner's action prompt, exactly once in the
  partner's talk prompt if it arrived by the partner's last talk turn, and exactly once in the tracker (method arms).
  Three checker bugs were found and fixed on the way (multi-line messages; the receiver reads at step s+1; an unparsed
  Talk is not a message). No real delivery loss remained.
- Every method arm imported `repo_s1/src/p2f/partnr/full_belief.py` (full-6); plain history imported none.
- With the queue fixed, the robots answer each other during negotiation (before: the same line three times). They also
  sometimes copy the partner's message word for word; to be measured in the pilots.
- **Truncation:** at LLawCo's 250-token answer cap, Qwen's advice/EVU/true-state arms had 38-47 answers cut off (before the
  action) per 2 episodes; plain and full had 0-2. Fixed for every condition: cap 1024 (`P2F_MAX_TOKENS`), parser 512.
  Re-check running (`results_s1_smoke_mt`).
- **Thinking:** Qwen with thinking hit the 6,250-token cap in ~30% of calls (repetition loops; median reasoning 549
  chars, 90th percentile 11,556). Re-check with Qwen's recommended top_k 20 + presence penalty 1.5 running
  (`results_s1_think`); Gemma unchanged (3-7% cut-offs).

## Manual belief-transition audit (BLOCK logs, `P2F_LOG_BLOCKS=1`)
Read the blocks of every full / full_t / full_t_o episode of the smoke test:
- Blocks update when messages arrive and when the map changes; the oracle arms label locations "TRUE location (oracle)".
- **Found:** plans whose target is relative or vague ("a different table in the living room", "in the rooms") could never
  be confirmed, so they stayed "pending" all episode. Fixed in full-7 (targets matched on place words; "different" needs
  a new place; no place words = no stated place), with tests.
- **Found:** division of labour by room ("I'll check the living room, you check the bedroom", objects called "the
  objects") produces no entry at all; the block then says "plans: none" although the partner did commit. Not fixed in
  Stage 0: room-level responsibility is part of the roadmap's responsibility tracking (P2). Noted as a known limit.
- Parsed acts are now logged per message (`[p2f] acts ...`) for the next audit.

## Pilot-code smoke (`results_s2_smoke`, `results_s2_think`; `repo_s2`/`LLawCo_s2`, full-7, cap 1024; Dec 4, 01:43-03:05)
- **Thinking off:** Gemma delivery OK on all 7 conditions. Qwen 6 of 7; `full_t_o` episode 370 failed: the partner read one
  message 4 times (steps 7-10) and the tracker ingested it 4 times.
  - **Cause (simulator side, every condition):** when no robot produces a motion (here both `Pick[vase_0]` failed at
    once), LLawCo's runner does not step the simulator and gives the planners the SAME observation again, with its
    speech events. Fixed in `patch_s0f` (each batch of speech events gets a serial number; a planner reads a batch once).
  - The checker only looked at step s+1, so a re-delivery at a later step could pass in arms without a tracker. It now
    counts every copy of a sender's text in the receiver's trace (must equal the number of times it was sent). Re-run on
    `results_s2_smoke`: this episode is the only re-delivery.
- **Oracle check** (`s0_oracle_check.py`): OK on both models after one checker fix. A Gemma "mismatch" was real physics:
  `Place[vase_0, on, table_39]` succeeded but the vase ended on the floor; the simulator's own observation and the oracle
  block both said floor. The check now accepts the Place target or the location the simulator reports right after.
- **Oracle-arm design problem (open, for review 04):** the true-state block names objects the robot has not found yet.
  Robots then call `Pick[vase_0]` and get "Node with name vase_0 not present in the graph" again and again (Qwen
  `full_t_o` episode 370: both robots, 10+ times). So the oracle gives information the robot cannot act on without
  exploring first; read naively, `state_o` would understate what accurate state information is worth.
- **Thinking on: FAILED (format check).**
  - Gemma 4 marks reasoning with `<|channel>thought ... <channel|>`; vLLM deletes these special tokens by default, so
    the reasoning was taken as the answer (93 of the `full_t` calls began with "thought"); its reasoning appeared in
    messages and actions; `advice_t` produced no metrics block.
  - Qwen's template opens `<think>` in the prompt; 1 answer in `full_t` had no `</think>` and its reasoning ("Thinking
    Process: ...") went out as a message; 4 messages failed delivery checks in total.
  - Fixed in `patch_s0f`: thinking mode asks the server to keep special tokens, removes the Gemma channel, and treats an
    unclosed channel or a Qwen answer without `</think>` as unclosed reasoning (empty answer, logged). Probed live on
    both servers before the fix (`skip_special_tokens` false keeps `<|channel>...<channel|>`; no trailing tokens).
- Re-run of both checks on the new copy `repo_s3`/`LLawCo_s3` (commit e38bdd4): `results_s3_smoke`, `results_s3_think`.

## Pilot-code re-run on `repo_s3`/`LLawCo_s3` (commit e38bdd4 + final checkers; Dec 4, 11:35-18:07)
- **Thinking off** (`results_s3_smoke`, 7 conditions x 2 models x 2 episodes): delivery OK and oracle OK on both models
  (`docs/roadmap/smoke/s3_smoke_*.txt`). Cut-offs: 1 in ~1,500 planner steps (Qwen `state_o`); no unparsed answers
  (`s3_format_off.txt`). The stale-speech fix fired 62 times in Qwen `full_t_o` (both robots stuck on Pick of objects
  they had not found: the open oracle-arm problem), and 0 times elsewhere.
- **Thinking on** (`results_s3_think`, raw/full_t/advice_t/evu_t; Qwen top_k 20 + presence 1.5): **no reasoning text in
  any action or message**; cut-off rate per model/arm 0-4.2% of thinking calls (worst Gemma `full_t` 3/71), all under 5%;
  each cut-off is an unclosed reasoning, answer dropped (`s3_format_on.txt`). Delivery OK on both models with the final
  checker (`s3_think_*.txt`).
  - Checker changes found by this run: a dropped answer becomes an EMPTY message, which is delivered once and ingested
    once; the checker ignored empty sends (now counted). Qwen `evu_t` sent its ESTIMATE/VERIFY/UPDATE notes as a message
    (model behaviour under thinking, not leaked reasoning); it contains a blank line, and dialogue lines split at blank
    lines, so it is matched by prefix. Tests added (95 pass). The final checker still fails the s2 runs for the s2 bugs.
- Known for the pilots: empty messages after a dropped answer, and EVU notes sent as messages, are counted per arm.

## Review 04 fixes and the `repo_s4`/`LLawCo_s4` checks (Dec 4, 18:42-19:47; checkers finalized 22:00)
Review 04 (`reviews/review_04.md`) held all pilots. Fixed in `patch_s0g` + checkers:
- Speech: the batch serial travels with the batch; pending speech is cleared on reset; `<|SEP|>` splits once (talk skill
  and reader); every event is logged when the simulator emits it and when a planner reads it, with a hash and the full
  text. A talk turn whose answer was dropped emits no speech (logged, the robot Waits).
- Thinking: an answer cut off by the token limit, even after the reasoning closed, and a Gemma answer starting with the
  bare "thought" label, are dropped (logged with the reason).
- Oracle arms: option B (review 04): the action-time block ends with a note to reach an object before Pick; the true
  rows behind each block are logged (`[p2f] TRUTH`).
- Delivery check, exact mode: every emitted event is read once by the other robot (same hash), and its exact text is in
  the receiver's action trace and talk prompt (and tracker, method arms). Reads by a robot that had already stopped
  (Done or a cap) are counted separately: they reach no prompt by design.
- Oracle check, exact mode: every object row of every block equals the true-graph row logged with it; in `state_o` every
  true object must be listed; Pick/Place checks use each action's own result.
- Launchers always set `P2F_THINKING` (0/1) explicitly. Re-running `patch_llawco.py --s0` is a no-op (verified by diff;
  an earlier version re-applied two patches whose marker lines later patches had rewritten, which would have skipped all
  speech: caught before any run).

s4 evidence (`smoke/s4_*.txt`): delivery exact OK on all four runs (Qwen off: 206 events sent, 206 read, 36 read by a
robot that had stopped; Gemma off 173/173; Qwen on 94/94, 1 late; Gemma on 96/96). Oracle exact OK (2,149 block rows,
0 mismatches). Format: thinking off 1 cut-off in ~1,700 steps; thinking on 0 leaks, cut-offs 0-4.4% per arm (all
"cut off" drops), 3 talk turns skipped. Option B: Qwen `state_o` Pick on unseen objects 14 -> 1; Qwen `full_t_o` 75 -> 45
(42 of them one robot in one episode, repeating Pick[vase_0] despite the note): a known limit, not tuned further.

**Spot-check of full-7 transitions (s4, `full_t`):** Gemma episode 369 correct for named objects (plans stay "plans, not
facts" until each object is seen on the bedroom table, one by one). Collective references ("I will move the objects")
create no entry for the partner (known limit, like room-level division of labour). **Error found in Qwen episode 370:**
the partner said it would move the vase, candle and bowl to "the living room table"; the robot first saw them on that
table, where they had been all along, and the block said "Already done (you saw it)": a plan turned into a fact by the
tracker itself. **full-8:** a move counts as done only if the object was seen somewhere else first (when it was said,
or held / elsewhere afterwards); otherwise "Seen at the target, but never seen moved there (it may have been there all
along)". 3 new tests; 7 older tests now record an off-target sighting first (100 tests pass). New copy
`repo_s5`/`LLawCo_s5` (commit e02c46d); all four checks re-running.

## Final checks on `repo_s5`/`LLawCo_s5` (commit e02c46d, full-8; Dec 4, 21:47-22:59)
Same four runs as s4 (2 dev episodes, ids 369/370; thinking off: 7 arms; thinking on: raw, full_t, advice_t, evu_t).
Evidence: `smoke/s5_*.txt`.
- **Delivery, exact mode: OK on all four runs.** Qwen off: 175 events sent, 175 read (1 by a robot that had stopped);
  Gemma off 170/170; Qwen on 93/93; Gemma on 94/94. No duplicate, lost, altered or stale message; tracker ingests match.
- **Oracle, exact mode: OK.** 1,743 block rows checked against the true graph logged with them (Qwen: 955 `state_o` +
  96 `full_t_o`; Gemma: 590 + 102), 0 mismatches; 59 simulator Pick/Place moves checked against the next block, 0
  mismatches; no true-state text in any ordinary arm.
- **Format, thinking off:** 1 cut-off in 1,499 planner steps (Qwen `advice_t`); 0 leaks, 0 unparsed, 0 tracebacks.
- **Format, thinking on:** 0 leaked reasoning, 0 bare-label drops, 0 tracebacks, 0 stale skips. Cut-offs (all dropped
  with reason "cut off") per thinking call: Qwen raw 0/86, advice_t 0/72, evu_t 2/68 (2.9%), full_t 3/79 (3.8%);
  Gemma raw 0/86, full_t 2/60 (3.3%), advice_t 3/73 (4.1%), **evu_t 5/95 (5.3%, just above the 5% gate)**. Unparsed
  actions: Gemma evu_t 8, advice_t 6, Qwen full_t 2, evu_t 2 (the planner's normal "can not be parsed, try again"
  retry). Talk turns skipped after a dropped answer: 6.
- **full-8 in use:** Qwen `full_t` blocks carry 60 "Seen at the target, but never seen moved there" lines, all from
  the episode-370 case that full-7 got wrong (vase, candle, bowl first seen on the living-room table, where they had
  been all along): the tracker no longer calls these "Already done". Gemma and the other arms: 0 such lines.
(Corrected after review 05: the s5 section first said 46 move checks and 1,733 thinking-off steps; the saved outputs
say 59 and 1,499. The 46 came from an older copy of the oracle checker on dl23 (`chk/`), not the frozen `repo_s5` one.)

**Review 05 verdict: hold all pilots** (`reviews/review_05.md`). Open: tracker completion cases (object leaves and comes
back; quantities; a switch between two matching targets), delivery checker gaps (per-event ids, receivers that never
plan again, exact match against the real requests and tracker), oracle checker gaps (episode scope, duplicate rows,
independent post-step state), thinking gate (Gemma `evu_t` 5.3% cut-offs; markerless Gemma reasoning; leak check too
narrow), and a recorded config/model/episode verification.
