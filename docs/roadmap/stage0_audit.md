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
