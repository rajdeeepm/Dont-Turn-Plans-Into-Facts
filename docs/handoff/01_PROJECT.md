# What we built, how, and why

## The problem
Agents that work together talk. A message can be a **report** ("I moved it"), an **intention** ("I'll move it"), a
**prediction**, a **request**, a **guess** or a **correction**. Only some of these are evidence that the world changed.
If an agent treats a plan as done, it stops early, skips work, or waits forever.

## Why it matters
Any group of AI agents that coordinates by messages (robots, coding agents, assistants working with people) can make
this mistake. Task success alone does not show *why* a team failed, so we test beliefs and actions separately.

## Questions
1. Do models treat plans as facts, even when they recognize the plan?
2. Does labeling messages and updating beliefs with fixed rules help, compared with strong alternatives?
3. Does the benefit come from the labels, or from the advice that comes with them?
4. Does it carry over to a 3D robot benchmark?

## How: the simulator (Stage 1)
- A small household world. Agent A follows a script; agent B is the language model we test.
- 100 base scenarios (30 dev, 70 test) x 22 combinations = 2,200 variants (1,540 test).
- Three things change independently: the kind of message, whether the action really happened, and what B sees later.
  So a misread message is never mixed up with a false report.
- Also: a busy ("high load") version, rewritten natural wording, and a blunt-wording set.
- We ask belief questions, and separately let B act for up to 12 steps.

## How: our method ("the layer")
1. A language model turns each message into a typed record (kind, object, place, time, correction or not).
2. Fixed rules update a belief store. Plans go in a partner list and never move objects. Reports are marked "reported".
   The agent's own observation wins.
3. A short text summary goes to the planner with the full history. **The summary also gives advice** (check, ask, or take
   over). That is why the advice-only control matters.

## Methods we compare (code names)
| Name in code | Meaning |
|---|---|
| `raw_history` | plain history |
| `speech_act_prompt` | explains what each message type means |
| `tagged_memory` | history with time and source tags |
| `evu_prompt` | Estimate-Verify-Update, prompt only |
| `coop_rules_prompt` | LLawCo-style rules, prompt only (not their training) |
| `simtom_prompt` | perspective-taking |
| `ours_notype` | same memory, no labels, no advice |
| **`ours_notype_guided`** | **same advice, no labels: the key control** |
| `ours` / `ours_gold` / `ours_learned` | our layer / perfect labels / small trained tracker |
| `oracle_state` | shows true object places |

## How: robot tests (Stage 2)
- **PARTNR-Dialog** (LLawCo): two language-model robots in Habitat. The public release lacked its message channel, so we
  rebuilt it (`scripts/stage2/restore_partnr_dialog.py`). Our rebuild may differ from the original.
- **EnactToM**: 299 tasks. Messages are mostly requests (76-86%); plans are only 1-3%, so our target mistake is rare there.

## Why these choices
- **Open models only:** no API budget, and anyone can reproduce it. Main models: Qwen3.5-9B and Gemma-4-12B.
- **29 model setups:** so the result is not based on two hand-picked models.
- **Thinking on and off:** thinking is off in the main grid; on for 300 test episodes per method.
- **Rules instead of training:** easy to inspect. A small trained tracker did about as well.
