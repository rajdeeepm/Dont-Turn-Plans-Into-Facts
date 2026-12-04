# Stage 1 forensics: first findings (Dec 4, 2026; model-made, NOT yet checked by a person)

Data: the Dec 3 runs (episodes 250-349, archived negative result; used here only to diagnose, never to tune).
Decision-level traces: `scripts/stage2/forensics.py` -> `outputs/forensics_dec3_all/` (200 model-episode records, plain
history and full method, two runs each) and `outputs/forensics_dec3/*.md` (the 17 paired cases, side by side).

## The 17 paired cases
Same as the roadmap: Qwen 8 where plain won both runs and ours lost both, 3 the other way; Gemma 2 and 4.

## Repeated-action loops (an agent repeats the same action 10+ times in a row)
| | runs with a loop | success with a loop | success without | most common looped action |
|---|---|---|---|---|
| Gemma, plain | 52.0% | 58.7% | 67.7% | Wait (104) |
| Gemma, full | **25.5%** | 52.9% | 65.1% | Wait (47), Navigate (4) |
| Qwen, plain | 65.5% | 42.7% | 62.3% | Wait (69), no usable action (41), Navigate (12) |
| Qwen, full | 67.0% | **27.6%** | 54.5% | Wait (51), **Navigate (39)**, no usable action (32) |

Reading (to be checked by people):
- **Gemma:** the method halves waiting loops, as designed (a plan is not a guarantee), but success does not rise; the
  roadmap's numbers show more unsuccessful early endings instead. Less waiting turned into stopping too early.
- **Qwen:** the method replaces waiting loops with **navigation loops** (68 navigation loops vs 14 in plain, counting
  every loop). About 40% of these loops have a thought that cites the partner's plan or request. Loops under the method
  are more often fatal (27.6% vs 42.7% success).

## Loops by method, all four methods (loops of 10+ identical actions; counts over 200 runs per row)
| | runs with a loop | Wait | Navigate | no usable action | Explore | Place | Pick |
|---|---|---|---|---|---|---|---|
| Gemma plain | 52% | 113 | 0 | 0 | 0 | 0 | 0 |
| Gemma full | 26% | 49 | 4 | 0 | 0 | 0 | 0 |
| Gemma advice only | 10% | 17 | 2 | 2 | 1 | 0 | 0 |
| Gemma EVU | 51% | 97 | 2 | 5 | 0 | 0 | 1 |
| Qwen plain | 66% | 84 | 14 | 47 | 2 | 3 | 1 |
| Qwen full | 67% | 58 | 68 | 43 | 7 | 8 | 10 |
| Qwen advice only | 78% | 14 | **103** | 54 | 13 | 17 | 17 |
| Qwen EVU | 94% | 41 | 14 | **233** | 4 | 17 | 2 |

Reading (to be checked by people): **the navigation loops come mainly from the advice** ("go and check, or do it
yourself"): advice alone produces the most (103), the full method fewer (68), plain history few (14). The labels reduce
them but do not remove them. This supports the roadmap's point that "I do not know whether my partner finished" must not
become "I should go and do it myself". Qwen's EVU runs are dominated by answers with no usable action (cut off at the
250-token limit), as found on Dec 3.

## Concrete mechanisms seen in the paired cases
1. **Stale request + name mismatch (Qwen 343, full run 1):** the partner asked "look for the phone in the living room".
   The object is `cellphone_0`; `refers_to("cellphone_0", "phone")` is false, so the request never clears and the robot
   explores the living room 20 times in a row until the step cap. Entity grounding failure (roadmap 7, component 2).
2. **Failed-action loops (Qwen 343 agent 1, 322):** the same failing Place or Navigate 20-30 times. These also occur under
   plain history, but more often under the method (Qwen fails 13.6 vs 7.8 actions per run in the 8 plain-won cases).
3. **Waiting on the partner forever (Qwen 252, full run 1, agent 1):** 30+ Wait[] after its own part is done, while the
   partner holds the last apple. The advice says "do not wait idly"; the planner still waits.
4. **Negotiation is broken in every condition:** both robots repeat the same opening line three times because the talk
   prompt never shows the partner's reply (the LLawCo queue bug; fixed in Stage 0 for all conditions).

## Next
- Same extraction for advice-only and EVU runs (is the navigation loop from the labels or from the advice?).
- Re-run the message parser offline on the Dec 3 dialogue to count requests/plans whose object never matches any
  simulator object name (like phone/cellphone).
- Human validation of a failure taxonomy (team task).
