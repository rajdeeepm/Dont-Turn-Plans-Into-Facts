# Review 04 (GPT 6.2 Sol via Codex CLI, read-only; Dec 4 evening). Prompt: prompt_04.md

## Fixes

- **Stale delivery is fixed in the normal loop.** Both planners see the same batch, and each reads its serial once even when the runner skips `env.step`. Remaining paths can lose or leak speech across episode boundaries. A literal `<|SEP|>` in the body drops the event, a receiver that is already done never drains its queue into the prompts, and an exception after enqueueing can carry pending speech across reset. Put the serial on the batch itself, clear pending speech on reset, and split the sender delimiter once. [LLawCo runner](https://github.com/merlresearch/llawco/blob/main/LLawCo_partnr/habitat_llm/evaluation/evaluation_runner.py#L554-L590)
- **Reasoning stripping works for the observed formats.** Mocked completions confirmed that closed Gemma and Qwen reasoning is removed and recognized unclosed reasoning is dropped. Markerless Gemma reasoning and partial answers cut off after the closing marker still reach the planner. A dropped talk answer should log a skipped turn and emit no speech. `Talk[]` currently forces a partner replan and can invoke the tracker.
- **Count empty sends in the s3 audit. Replace prefix matching.** The planner preserves blank lines. The checker clips them, and my probe accepted both a missing suffix and an altered suffix. The sender regex also combined a failed `Talk` with a later successful one. Compare complete payloads by event ID or hash. For the oracle check, compare the exact post-step simulator location or holder. My probes passed with a wrong floor, a wrong holder, and a missing row.

## Evidence

**OFF smoke passed. Stage 0 stays open.** The saved summaries cover both development episodes in all seven arms, with 62 stale-batch skips, one cutoff in 1,526 planner steps, and zero unparsed outputs. All 95 tests passed locally. The checker gaps leave exact delivery unverified, and the documented manual trajectory audit predates s3.

**ON passes the pooled cutoff threshold. The full format gate is still open.** Every model/arm is below 5% and the summary reports zero leaks. It records **11 cutoffs, 10 unclosed drops, and 14 unparsed outputs**. Reconcile the extra cutoff and verify stop behavior and action legality from the actual action and talk requests. I reviewed the saved summaries and ran local probes. The live Habitat traces were unavailable.

## Oracle arm

**Choose B for Pilot B.** Tell both oracle robots at action time to navigate or explore until the object is in their own map before calling `Pick`. Keep C as a separate perfect-perception rung. With B, `state_o` versus `raw` measures access to true locations **plus the instruction for reaching them**. A gain shows this planner can use that package, and a tie leaves discovery and execution open. `full_t_o` versus `full_t` measures the effect of the true-graph input plus that instruction on the full method. `full_t_o` versus `state_o` still mixes commitment information, advice, coverage, and negotiation exposure.

## Verdict

- **Pilot A OFF — hold** for the exact-payload recheck and full-7 trajectory spot-check. Freeze `repo_s3`/`LLawCo_s3` and explicitly set thinking OFF, since the launcher can inherit `P2F_THINKING=1`.
- **Pilot B — hold** for the shared OFF gate, then smoke-test option B with an unseen-object approach and a simulator-verified move and handoff.
- **Pilot A ON — hold** for the shared gate, dropped-answer handling, and the action/talk format recheck on the frozen settings. Pilot B’s outcome is independent.

No files were edited.
