# Pilot plan for roadmap Stages 2 and 3 (written Dec 4, 2026, before any pilot result)

These are **development pilots**: they decide what to build and test next. They are not the paper's test. The final test
(303 untouched episodes in 6 unseen scenes) runs only after the method and its plan are frozen.

## Setup shared by both pilots
- Code: Stage 0 checkout (`LLawCo_s0`, belief tracker full-5), message queue fixed for every condition.
- Episodes: `p2f_dev` positions 2-31 (30 episodes; positions 0-1 were the smoke test). Same episodes in every condition.
- Models: Qwen3.5-9B and Gemma-4-12B. Two runs of every condition (vLLM is not batch-invariant).
- Conditions use the talk hook (`_t`): the method's block is also shown while negotiating.
- Machines: dl23 GPUs 4-7 (dl21 not used after noon Dec 4).

## Pilot A (Stage 3): thinking on vs off
Conditions: plain history (`raw`), full method (`full_t`), advice without labels (`advice_t`), EVU (`evu_t`); thinking off
and thinking on (`P2F_THINKING=1`: sampling 0.6/0.95, +6,000 tokens, reasoning stripped before the action is parsed).
2 models x 4 conditions x 2 thinking settings x 2 runs x 30 episodes = 960 episodes.
Questions, in order:
1. Does thinking change how the full method compares with plain history (full - raw, thinking on vs off)?
2. full - advice and full - EVU, both thinking settings.
Before scoring: thinking runs must show no reasoning text in the parsed actions and a cut-off rate under 5% of calls.
Known confound: thinking also changes sampling and the token limit; we report it as one switch and say so.

## Pilot B (Stage 2): oracle ladder (thinking off)
Conditions: `raw`, `full_t` (shared with Pilot A), `full_t_o` (full method, block built from the TRUE world graph),
`state_o` (only the true locations of all objects; stock dialogue; no labels, no advice).
2 models x 2 new conditions x 2 runs x 30 episodes = 240 more episodes.
Reading (fixed now):
- `state_o` >> raw: accurate state information helps this planner; the bottleneck is belief accuracy.
- `state_o` ~ raw: even perfect location information does not help; the bottleneck is how the planner acts.
- `full_t_o` vs `full_t`: how much our tracker's errors cost the method.
- `full_t_o` vs `state_o`: whether partner-commitment information adds anything over the true state.
Not yet in the ladder: human-validated speech acts (needs people) and the commitment-aware policy (Stage 5).

## Numbers
Success (two runs averaged per episode), progress, termination reasons (`episode_log.py`), loops of 10+ identical actions,
delivered messages, cut-offs, parse errors. Paired differences with 95% bootstrap ranges over episodes within model.
With 30 episodes only effects of roughly 15+ points can be seen: the pilots are for direction and mechanism, and every
claim made from them is labeled "pilot". Nothing from them enters the final test.
