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
