# Review 02 (GPT 6.2 Sol, high, Codex CLI, read-only), Dec 4 2026

Prompt: prompt_02.md

# Fixed?

I ran read-only Python probes and the full test suite. **82 tests passed.** I did not run Habitat or inspect the live smoke logs.

| Review 01 issue | Status | Evidence |
|---|---|---|
| 1. Checkout and pins | **Partly fixed** | The checked-in planner and launcher now point to `repo_s0/src`, and the planner logs the imported file. Resume compares source hashes, vLLM version and the local HF `refs/main`. It still does not verify the loaded model revision, effective Habitat config or dependency set. `run_partnr_dialog.py:84–125` |
| 2. Episode pairing | **Partly fixed** | `--episodes 369` mapped to offset 0. Cached subsets and wrong IDs were rejected, and the split builder excluded an exact renumbered copy. A mock log with duplicate IDs and empty metrics still returned `ids_ok=True`. Scene and seed checks are absent, and the driver still summarizes after a chunk fails validation. `run_partnr_dialog.py:128–185,252–271` |
| 3. Observation and negative evidence | **Partly fixed** | Dropped objects retain their last location. The wrong-room and partial-find fixtures pass. An unchanged row still advances the sighting timestamp, and a stale row first read after a plan can complete it. LLawCo’s `unknown in an unknown room` was labeled `OBSERVED` and completed a search in my probe. A successful `Explore` still stands in for coverage. `full_belief.py:104–105,147–154,195–220,261–267` |
| 4. Grounding and replacement | **Partly fixed** | Phone matching, `all cups` with a known unknown, the two-ID destination and the `cup_1` correction all passed. A late older plan no longer retracts the newer request, but both remain active after it arrives. `full_belief.py:60–84,156–179,195–209` |
| 5. Termination and counters | **Partly fixed** | The original three-message, parse-failure and duplicated graph-warning probes now count `3/1/1`. Missing metrics give `unfinished`, and explicit `Done` beats the replan counter. A vetoed `Done[]` at the cap still logs `done=True cap=True` and can become `both Done`. Timeouts still lack a per-episode cause. `roco_planner_comm.py:430–444`, `episode_log.py:44–87` |
| 6. Malformed inputs | **Partly fixed** | A missing separator no longer drops the next valid event, and `{"acts":[null]}` logs an empty parse. A nonnumeric sender still aborts delivery, and `{"acts":null}` raises outside the parser fallback. `roco_planner_comm.py:84–101`, `commitments.py:182–197` |

## Oracle

- **`state_o` is a useful location-access probe once verified in Habitat.** It adds locations and holdings at action time with stock dialogue. My mock showed that a missing full graph silently uses the private map and still labels it “true state.” Fail on missing or invalid oracle data and verify a move and a handoff against simulator state. A gain shows that this planner can use the extra information. A near-zero result leaves policy, prompt use, action failures and sample noise open. `roco_planner_comm.py:580–625`
- **`full_t_o` measures the effect of swapping the graph inside the current method.** It retains model-parsed acts and heuristic grounding, shows only matched objects, and calls privileged facts “OBSERVED by you.” Comparing it with `state_o` also changes advice, object coverage and negotiation exposure. Match the state block and injection timing before attributing a difference to commitments. The ladder still needs human-validated acts, oracle entity grounding, oracle commitment status and oracle beliefs with a commitment-aware policy. `full_belief.py:228–295`, `roadmap.txt:844–868`
- **No direct new oracle leak surfaced in the normal runner path.** It clears `P2F_ORACLE` for plain history, full, advice-only and EVU. Verify both roles’ live prompts and effective partial-observation config. If only one robot gets the oracle, it can relay privileged facts to its partner during negotiation. `run_partnr_dialog.py:141–152` · [LLawCo baseline configuration](https://raw.githubusercontent.com/merlresearch/llawco/main/LLawCo_partnr/habitat_llm/conf/baselines/roco_comm.yaml)

## Pilot plan

- The plan clearly labels both pilots as development and reserves the final scene holdout. The manifest puts the 30 pilot episodes in **three scenes, with 11, 11 and 8 episodes**. Two repeats measure run variability. The paired sample still has 30 episodes per model, and **15 points is no reliable detection threshold**. Report per-scene results and treat the intervals as exploratory.
- Fix the new analyzer before scoring. It uses the union of observed IDs. A mock with 29 episodes missing from every arm reported **100% on one episode**. Use the frozen 30 IDs, distinguish missing infrastructure runs from task failures, and compute the planned thinking-by-method interaction directly. `analyze_pilot.py:28–61`
- Follow Stage 0 verification with the Stage 2 oracle checks and a small Stage 3 format check before the full pilots. Stage 3 can proceed regardless of the oracle outcome. Thinking also removes the server-side stop sequence, and an unclosed `<think>` survived my probe. Validate legal actions, stop behavior and cutoff rates by model, condition and call type before scaling. Report the comparison as a decoding-configuration change unless those factors are separated. `openai_chat.py:118–147`

## Verdict

**No. `DELIVERY OK` alone is insufficient.** The checker printed it with zero traces, and its substring checks cannot establish exactly-once delivery or tracker ingestion. Require both expected smoke episodes in every intended arm, with step-level prompt and ingestion checks, verified imports and pairing, and a manual belief-transition audit. Fix the observation and accounting failures above, then clear the oracle and thinking checks for their respective pilots. `s0_check.py:35–66`, `roadmap.txt:773–791`
