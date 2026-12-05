# Pilot plan for roadmap Stages 2 and 3 (written Dec 4, 2026, before any pilot result)

These are **development pilots**: they decide what to build and test next. They are not the paper's test. The final test
(303 untouched episodes in 6 unseen scenes) runs only after the method and its plan are frozen.

## Setup shared by both pilots
- Code: `repo_s6` + checkout `LLawCo_s6` (commit 196eb31: belief tracker full-9, LLawCo patches s0-s0g as checked on
  `LLawCo_s5`, oracle option B hint; answer cap 1024 for every condition). Started Dec 5, 11:00, dl23 GPUs 4-7, out
  `stage2/pilot_s6_off` and `stage2/pilot_s6_on`, logs `logs/pilot_s6_*.log`.
- Started without a reviewer "go" (review 05 held; see `08_ROADMAP_EXECUTION.md`): the delivery and oracle code is the
  code checked in s5; the open checker gaps are closed after the fact on the pilot logs; the thinking-on gate (<5%
  cut-offs, no reasoning parsed) is applied per arm on the pilot's own 60 episodes before anything is scored.
- Episodes: `p2f_dev` positions 2-31 (30 frozen episode ids, in 3 scenes: 11, 11 and 8; positions 0-1 were the smoke
  test). Same episodes in every condition. Results are also shown per scene.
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
Known confound: thinking also changes sampling (0.6/0.95 vs greedy), the token limit and the server stop sequence; we
report it as one **decoding-configuration** change, not as "thinking" alone. The planned test is the interaction
(full - raw with thinking on) minus (full - raw with thinking off), paired by episode (`analyze_pilot.py interaction`).
Before the thinking pilot: a 2-episode format check per model and condition (legal actions, no reasoning text parsed as
an action, unclosed reasoning, stop behaviour, cut-off rate by call type).

## Pilot B (Stage 2): oracle ladder (thinking off)
Conditions: `raw`, `full_t` (shared with Pilot A), `full_t_o` (full method, block built from the TRUE world graph),
`state_o` (only the true locations of all objects; stock dialogue; no labels, no advice).
2 models x 2 new conditions x 2 runs x 30 episodes = 240 more episodes.
Reading (fixed now):
- `state_o` >> raw: accurate state information helps this planner; the bottleneck is belief accuracy.
- `state_o` ~ raw: even perfect location information does not help; the bottleneck is how the planner acts.
- `full_t_o` vs `full_t`: how much our tracker's errors cost the method.
- `full_t_o` vs `state_o`: whether partner-commitment information adds anything over the true state.
`state_o` fails loudly if the true graph is missing (no silent fallback). `full_t_o` swaps the graph inside the current
method (still model-parsed acts and heuristic matching, only matched objects shown), so `full_t_o` vs `state_o` also
differs in advice and coverage; we do not attribute that difference to commitments alone. Both robots get the oracle.
Not yet in the ladder: human-validated speech acts (needs people), oracle entity grounding, oracle commitment status, and
the commitment-aware policy (Stage 5).

## Numbers
Success (two runs averaged per episode), progress, termination reasons (`episode_log.py`), loops of 10+ identical actions,
delivered messages, cut-offs, parse errors. Paired differences with 95% bootstrap ranges over episodes within model.
30 episodes in 3 scenes is small: there is no reliable detection threshold, intervals are exploratory, and every claim
made from the pilots is labeled "pilot". Runs with no metrics block (crash, timeout, never started) are counted as
infrastructure failures, separately from task failures. Nothing from the pilots enters the final test.
