# What is true right now (checked Dec 3, 2026)

Full tables, wins and losses: `results/verified_numbers.md` (made by `scripts/check_claims.py`).

## Strongest results
| Result | Numbers | Know this too |
|---|---|---|
| **Thinking on: we beat all seven other methods** (`results/thinking_full.md`; plan written first) | Qwen 99.5 (advice 98.7, speech-act 94.4, EVU 93.2, plain 92.7). Gemma 99.8 (99.1, 95.3, 91.7, 91.1). All 1,540 test episodes, two runs | Labels add +0.8 [0.3, 1.3] and +0.7 [0.3, 1.1] over advice: small, near the ceiling. Most of the gain is advice. The other three (tagged memory, cooperation rules, memory only): Qwen 91.4 / 93.7 / 92.4, Gemma 91.9 / 91.4 / 91.1 |
| **Labels beat the same advice without labels on belief accuracy** | +4.3, +3.9 (Qwen normal, busy); +8.4, +10.5 (Gemma). Second scoring: +11 to +19 | EVU is higher on the original scoring in all four settings |
| **Almost no belief without evidence** | at most 0.1% in 8 settings; plain 0.5-5.7% | We answer "unknown" more, so we miss more true reports (5-7%) |
| **Success beats plain history** | Qwen 73.4 to 82.5; Gemma 88.4 to 93.2. Rerun noise about 0.5 | Advice-only ties us; EVU beats us on Qwen (86.9) |
| **Natural wording too** | +7.5 Qwen, +7.9 Gemma over plain | Ties EVU and the speech-act prompt |
| **Blunt plans, Qwen** | 15.1% to 0.1% | Advice-only gets 0.4% |
| **Knowing is not always enough** | Models that recognize every plan still err, 0 to 11.8% | Recognizing helps overall: 3.2% vs 8.3% |
| **Human check, round 1** | two people, 50 items, kappa 0.98 on message type | Small and templated; both are team members |

## Losses and limits
- **PARTNR-Dialog:** a **simplified version** of our layer (see 03_HISTORY, bug 9) lowers success by 2.9 points over 8 models
  [-5.4, -0.5]. Later versions did not help.
- **PARTNR-Dialog, fuller version** (`results/robot_full.md`; plan and scoring script written first; 100 episodes, two runs,
  thinking off): **LOSS, -7.0 [-12.5, -1.5]** against plain. Qwen -13.0 [-21.5, -4.5], Gemma -1.0 [-8.0, +6.0]. Advice alone
  -6.8 [-12.0, -1.5]; ours minus advice -0.3 [-5.5, +4.8]. Our +14.0 over EVU on Qwen is **not a fair win**: EVU gave 17.7
  answers with no usable action per episode (plain 5.3, ours 3.5, advice 6.2), likely from the 250-token limit.
- **EnactToM:** no effect (Gemma +0.7, Qwen 0.0; both ranges include zero).
- **Original scoring:** our layer has lower error than plain history in only 13 of 29 model setups. On the second scoring
  it is best in 28 of 29. The second scoring says "unknown" is right for an unverified report, which fits our design.
  **It was added after we first saw test results** (commit 42b9b00 follows 62a2ca5). Report both.
- **The blunt-wording set** was also built after seeing test results. It uses dev-style wording on unseen scenarios.
- **Most failures are not wrong beliefs:** 85 of 410 (Qwen) and 21 of 179 (Gemma) had a wrong belief when asked.
- **Cost:** about 2x the prompt tokens.
- **Noise:** rerunning one PARTNR condition moves one model by up to 8 points on test (12 on dev).

## Replay test: failed episodes that succeed after one change (%)
| | rerun | memory only | look first | true state | advice only | EVU | our layer |
|---|---|---|---|---|---|---|---|
| Qwen | 6.3 | 22.9 | 22.7 | 48.0 | 48.0 | 56.6 | 56.3 |
| Gemma | 5.6 | 21.2 | 40.8 | 84.9 | 51.4 | 53.1 | 79.3 |

Our layer adds a belief summary *and* advice, so this is not a pure test of fixing beliefs.

## Claims we took back. Do not repeat these
| Old claim | Why it is wrong |
|---|---|
| "87.5% of errors are on understood messages, so it is not comprehension" | 94% of messages are understood, so most errors land there anyway. It also mixed in dev data |
| "Bigger models are worse" / "scale does not help" | Cherry-picked six models. No clear size trend |
| "Errors go 0.2% to 7.3% under load" | Dev data mixed in. Test: 0.0% to 3.1% |
| "Thinking removes the error for both models" | Qwen 15.1 to 1.9 on blunt wording; Gemma 1.0 to 1.2 |
| "The gain on blunt plans comes from labels" | Advice without labels gets 0.4% |
| "Correcting the belief rescues 57-79%" | That condition also added advice |
| "The belief a model reports is not the one it acts on" | Advice explains it at least as well |
| "Perfect information does not help in PARTNR" | That check used parsed messages and name matching, could be wrong, and only warned (at most twice per kind) |
| "Message-time labels cost 4.2 points" | Three of the four models were chosen partly because the method hurt them. Use -2.9 (all 8) |
| "A generic reminder costs 13 points" | Left out a model. All three: -7.1 [-17.1, +2.9] |
| "42% of PARTNR failures are this mistake" | Keyword rules; **no human has checked them** |
| PARTNR "Gemma-12B +6.0" (Nov 20) | A bug leaked memory between episodes. Invalid |
