# Don't Turn Plans Into Facts: the embodied-agent (robot) arm

Written Dec 7, 2026. Everything here is a **development pilot** on PARTNR-Dialog dev episodes unless marked otherwise.
The 303 held-out test episodes have not been touched. Numbers come from the files in `tables/` and `checks/`.

> **Correction (Dec 10, 2026) — read this first.** All numbers below are unchanged and remain valid *for the
> configuration they were measured in*. What changed is how to read them:
> 1. The thinking-OFF runs used **greedy decoding** (temperature 0). A later decoding ablation (Dec 8,
>    `pilots/decoding_ablation.md`, 720 runs) found that with Qwen's recommended sampling (0.7 / 0.8 / top-k 20) and
>    thinking still off, our method no longer hurts (-1.7 [-8.3, +5.0]; 0.0 [-10.0, +11.7] with presence penalty 1.5).
>    With thinking on plus presence penalty 1.5, it is +8.3 [0.0, +18.3] (pilot, 30 dev episodes, interval touches zero).
>    So the "any added block hurts Qwen" finding is a property of **greedy decoding in this setup**, not of the
>    information in the block. Which part of the greedy setting causes it has not been isolated.
> 2. The withheld-location result (4.4) shows that a block can hurt even when it reveals no locations. It does
>    **not** show that the block's content is irrelevant; it only shows that format/length effects exist under greedy
>    decoding and must be separated from informational value.
> 3. The Gemma runs also used greedy decoding (thinking off); Gemma under its recommended settings is not yet measured.
> 4. A later automatic count (`pilots/plan_prevalence.md`) found the plan-as-fact failure explains at most 1 of 14
>    failed plain-history runs in PARTNR-Dialog (needs a human check). This is why no gain is possible here.

## 1. The short version

| | Qwen3.5-9B | Gemma-4-12B |
|---|---|---|
| Our method vs plain history, thinking OFF | **worse: -20.0** [-31.7, -10.0] | **no clear difference: +1.7** [-8.3, +10.0] |
| Our method vs plain history, thinking ON | no clear difference: +1.7 [-5.0, +8.3] | not usable (Gemma fails the thinking check) |
| Earlier 100-episode robot test (course project, older code) | worse: -13.0 [-21.5, -4.5] | no clear difference: -1.0 [-8.0, +6.0] |

- **Qwen without thinking is hurt by any block we add to its prompt**: our method, advice only, EVU, even the true
  object locations, and even the same rows with every location hidden. With thinking on, the harm is no longer visible.
- **Gemma is not hurt, but it is not helped either.** Every arm is within a few points of plain history (87-90%), and
  every interval includes zero. *We cannot claim our method works on Gemma robots*; we can say it does no harm there.
- **Why neither model gains**: in these episodes plain history already succeeds about 85-90% of the time, and its few
  failures are mostly waiting or looping, not acting on a partner's plan as if it were done. The failure our method
  targets is rare in PARTNR-Dialog (as it was in EnactToM, where plans are 1-3% of messages).
- **What would test the method on robots**: a scripted partner that announces plans and sometimes does not carry them
  out (roadmap Stage 5), so the plan-as-fact failure actually happens.

## 2. Setup

- **Benchmark:** PARTNR-Dialog (LLawCo, Zhou et al. 2026): two language-model robots in a 3D house (Habitat) that must
  coordinate by messages. The public release lacked the message channel; **we rebuilt it** (may differ from the authors').
  A known bug in the public code (the talk prompt misses the partner's newest message) affects every arm equally.
- **Models:** Qwen3.5-9B and Gemma-4-12B, served with vLLM on dl23 GPUs 4-7. Each robot runs the same model.
- **Episodes:** `p2f_dev` positions 2-31 (30 episodes in 3 scenes), the same episodes in every arm, **two runs** of every
  arm (vLLM is not exactly repeatable). Positions 0-1 were used for set-up checks.
- **Decoding:** thinking OFF = greedy, answer limit 1,024 tokens. Thinking ON = sampling (0.6 / 0.95), +6,000 tokens for
  reasoning, reasoning removed before the action is read. Turning thinking on changes all of these at once, so we
  report it as one *decoding-configuration* change, not "thinking" alone.
- **Arms** (the block is shown to the planner; `_t` = also shown while the robots negotiate):

| arm | what the robot gets on top of the normal chat history |
|---|---|
| `raw` | nothing (plain history) |
| `full_t` | our method: typed memory of partner statements + advice (tracker version full-11) |
| `advice_t` | the same advice, no message labels |
| `evu_t` | EVU prompt (estimate, verify, update) |
| `full_t_o` | our method, built from the simulator's TRUE world graph |
| `state_o` | the true location of every object, plus a hint ("go to an object before Pick") |

- **Frozen code:** pilots on `repo_s7` / `LLawCo_s7` (commit de70cfb); oracle test on `repo_s8` / `LLawCo_s8`
  (commit 32dc360, differs only in the test's switches). Every arm was confirmed to load the intended code.

## 3. Was the infrastructure trustworthy? (Stage 0 and after-the-fact checks)

| check | result |
|---|---|
| Message delivery (every message read once, unaltered, by the other robot; same text in its prompts) | **OK in every arm, both models, all pilots** (14,619 sends matched to reads in the pilots) |
| True-state blocks vs the simulator's true graph | **0 mismatches** in ~26,000 rows (pilots) and ~23,000 rows (oracle test) |
| Hidden-location rows in the oracle test | **0 leaks** in ~32,000 rows |
| Placed object not where the Place targeted | 26 (pilots) + 30 (oracle test) flags: the simulator's own physics (e.g. a vase placed on a chair that the true graph puts on the table next to it). Shown correctly; not an error in our code |
| Thinking check (<5% answers cut off, no reasoning in actions/messages) | Qwen **passes** (1.4-3.7%); Gemma **fails** (4.5-11.5%: its reasoning loops "Wait, I'll just wait." until the limit). Qwen EVU also fails (its own "Thought: ESTIMATE" text reached 4 actions and 2 messages). Failing arms are diagnostics only |
| Crashes / unfinished runs | 0 of 1,500 runs (1,200 pilot + 300 oracle test) |

Getting here took five review rounds with GPT 6.2 Sol (reviews 04-10 in `reviews/`): stale message re-delivery,
reasoning leaking into actions, checker gaps, and tracker bugs (a plan shown as "done" when an object had been at the
target all along) were found and fixed before the pilots counted.

## 4. Results

### 4.1 Thinking OFF (Pilot A off + Pilot B), success %, 30 episodes x 2 runs

| arm | Qwen | vs plain | Gemma | vs plain |
|---|---|---|---|---|
| plain history | 90.0 | | 86.7 | |
| our method | 70.0 | **-20.0** [-31.7, -10.0] | 88.3 | +1.7 [-8.3, +10.0] |
| advice only | 71.7 | -18.3 [-30.0, -8.3] | 90.0 | +3.3 [-3.3, +10.0] |
| EVU | 76.7 | -13.3 [-25.0, -3.3] | 88.3 | +1.7 [-3.3, +6.7] |
| our method + true state | 73.3 | -16.7 [-28.3, -5.0] | 90.0 | +3.3 [+0.0, +8.3] |
| true locations only | 71.7 | -18.3 [-30.0, -6.7] | 90.0 | +3.3 [-3.3, +10.0] |

Qwen's loss appears in both runs and all three scenes. Gemma: no arm differs clearly; some blocks reduce its repetition
loops (28% of episodes with plain history; 7% with true locations, 12% with advice only) without raising success.

### 4.2 Thinking ON (Pilot A on), success %

| arm | Qwen | vs plain | change from turning thinking on (vs plain) |
|---|---|---|---|
| plain history | 86.7 | | |
| our method | 88.3 | +1.7 [-5.0, +8.3] | **+21.7** [+10.0, +35.0] |
| advice only | 85.0 | -1.7 [-8.3, +5.0] | +16.7 [+3.3, +31.7] |
| EVU (fails the format check) | 88.3 | +1.7 [-3.3, +6.7] | +15.0 [+3.3, +30.0] (diagnostic) |

With thinking on, Qwen's repetition loops with our method fall from 55% to 5% of episodes. Gemma ON (all arms 91.7-93.3)
is not usable: it fails the thinking check.

### 4.3 How Qwen fails (loop audit over all runs, thinking OFF)

| arm (60 runs) | failed | repeats a failing action | repeats a successful action | waits on partner |
|---|---|---|---|---|
| plain history | 6 | 0 | 0 | 4 |
| our method | 18 | 4 | 6 | 5 |
| advice only | 17 | 8 | 4 | 2 |
| true locations only | 17 | 7 | 3 | 0 |

The extra failures are mostly Qwen resending an action that keeps erroring (e.g. a malformed Place command 41 times) or
redoing one that already worked (navigating to the same place 30+ times), not waiting on a partner's plan. Example
episodes are in `checks/qwen_failure_reading.md`.

### 4.4 What in the block hurts Qwen? (Stage 4 oracle test, thinking OFF)

Same 30 episodes x 2 runs, fresh plain reference. "Withheld" = the same object rows, every location replaced by the
word "withheld".

| arm | success | vs plain |
|---|---|---|
| plain history | 85.0 | |
| true locations + hint | 75.0 | -10.0 [-21.7, +1.7] |
| true locations, no hint | 73.3 | -11.7 [-23.3, -1.7] |
| withheld + hint | 68.3 | -16.7 [-25.0, -8.3] |
| withheld, no hint | 73.3 | -11.7 [-21.7, -3.3] |

True minus withheld: +6.7 [-8.3, +21.7] (hint) and 0.0 [-15.0, +15.0] (no hint). No hint minus hint: -1.7 and +5.0
(both unclear). **Under greedy decoding, a block of object rows by itself lowers Qwen's success; whether the rows are true, and whether the
hint is there, makes no measurable difference** (this does not show that content is irrelevant; see the Dec 10 correction). Knowing every object's true location gives Qwen no measurable benefit.

### 4.5 Earlier robot test (course project; older code version, episodes 250-349, 100 episodes x 2 runs)

| | plain | our method | advice only | EVU | our method minus plain |
|---|---|---|---|---|---|
| Qwen | 49.5 | 36.5 | 40.0 | 22.5 | -13.0 [-21.5, -4.5] |
| Gemma | 63.0 | 62.0 | 59.0 | 67.0 | -1.0 [-8.0, +6.0] |

Same pattern: Qwen hurt, Gemma unchanged. (EVU's very low Qwen score there was likely the old 250-token answer limit.)

## 5. What we can and cannot claim (agreed with GPT review 09)

**Can claim (as pilots, 30 episodes, 3 scenes):**
- Qwen3.5-9B with thinking off **and greedy decoding** is hurt by any added block, including true locations and hidden-location rows (Dec 10: not seen under recommended sampling; see the correction at the top).
- Under the thinking-on configuration that harm is no longer visible (one decoding-configuration change).
- Gemma-4-12B shows no clear success difference for any arm.
- The infrastructure checks passed (delivery, true-state blocks, masking).

**Cannot claim:**
- That our method works (or helps) on robots, for either model.
- That the message labels add anything on robots (our method vs advice only: -1.7 [-13.3, +10.0] off, +3.3 [-3.3, +11.7] on).
- That "thinking" alone causes the Qwen change (sampling and token limits change with it).
- That the robots' bottleneck is "acting, not believing" in general: true locations did not help, but this is one
  planner, one benchmark, 30 episodes.

## 6. Known limits
- Small samples: 30 episodes in 3 scenes; intervals are about +/-15 points.
- Our rebuild of PARTNR-Dialog's message channel may differ from the original.
- The tracker can mark a move done but cannot say who did it; it reads the true graph only when a message arrives or the
  robot replans (oracle arms).
- Gemma's thinking-on runs fail the format check, so the thinking comparison exists for Qwen only.

## 7. Next
1. **Scripted-partner robot test (Stage 5):** a partner that announces plans and sometimes does not do them, so the
   plan-as-fact failure occurs; compare plain, advice only, our method and EVU, typed vs untyped memory under the same
   policy. This is the experiment that can show whether the method helps embodied agents.
2. Clean advice test in the text simulator (plain history + our advice text only).
3. Human labels for 296 real robot messages (two annotators, blind).

## Contents of this package
- `tables/`: pilot tables (thinking off, on, oracle test) and the earlier 100-episode test.
- `checks/`: delivery, oracle, thinking and loop audits; per-episode Qwen outcomes; the failure reading.
- `reviews/`: GPT 6.2 Sol reviews 04-10 (and the prompts we sent).
- `plan/`: the pilot plan written before results, the execution log, the Stage 0 audit.
- `code/`: the scripts that ran and checked everything.

*How AI was used:* an AI assistant (Claude Code, directed by Rajdeep) wrote most of the code, ran and analyzed the
experiments and drafted this report; GPT 6.2 Sol reviewed each step. All numbers were re-read from the saved outputs.
