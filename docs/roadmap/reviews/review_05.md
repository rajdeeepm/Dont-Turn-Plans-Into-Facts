## Review-04 points

| Point | Status | Evidence |
|---|---|---|
| Stale batches, delimiter, reset, patch idempotence | **Fixed in the normal loop.** | The serial travels with the batch and reset clears queued speech. A local probe preserved a multiline payload containing `<\|SEP\|>` and read it once on replay. Reapplying s0b/s0f/s0g made zero writes to the in-memory s5 snapshot. |
| Dropped talk and reasoning | **Partly fixed.** | Empty talk returns `Wait[]` and emits no speech. Cutoffs after a closing marker and Gemma’s exact `thought\n` prefix are dropped. Markerless Gemma reasoning and a `thought\r\n` variant still passed through my mock. |
| Exact delivery and oracle checks | **Partly fixed.** | Full send payloads and receive hashes replace the old normalized-prefix comparison on the s5 path. The oracle lookup stops at the next action marker. Both checkers still accepted bad cases. |
| Explicit thinking mode and oracle option B | **Fixed in code.** | `pilot.sh` sets the requested mode. The smoke launcher records the exported mode and defaults to OFF. Both oracle arms get the approach-before-`Pick` hint at action time. The s5 summaries do not show a controlled unseen-object approach and handoff. |

## Full-8

**It fixes the s4 first-sighting error, but completion still has bugs.** The s5 Qwen `full_t` audit records the vase, candle and bowl as seen at the target without claiming a move. My probes reproduced that and confirmed that a held object followed by a placement counts as a transition.

- **Missed completion:** An object at the target when the plan arrives can leave and return while the plan stays `already` forever. Even without the latch, returning to the exact baseline row takes the `already` branch before history is checked. While the object is away, the plan also stays out of the pending list.
- **Quantities:** With `both`, one object already at the target plus one observed arriving leaves the destination satisfied and the two moves unverified. The output needs to distinguish those states. `All` can latch after one known cup and stay done when another eligible cup is discovered elsewhere.
- **False completion:** The mask accepts any change from the baseline row. A switch between two tables that both satisfy “table” counts as completion even though the stated destination already held. Held-to-target evidence also cannot establish who did the work. In `full_t_o`, the true graph is sampled at receipt and replans. A move already reflected at receipt, or an off-and-back between samples, can be missed. Keep move evidence, destination satisfaction, and actor attribution distinct. [Tracker](<src/p2f/partnr/full_belief.py:256>)

## Checkers

- **Delivery is unsound even without collisions.** An active receiver with no later `delivered` marker can lose a message and pass. A missing read can be hidden by a duplicate read of another identical send because pairing has no event ID or expected batch. A stale extra prompt entry at another step or an altered entry that preserves the searched substring can pass. Tracker matching sees only 60 characters. A stopped receiver’s missing read is silently omitted, and a read logged after stop bypasses prompt checks even if it leaked into a prompt. Require per-event IDs, explicit receiver and stop status, and exact matching against actual requests and tracker ingests. [Delivery checker](<scripts/stage2/s0_check.py:64>)
- **Oracle row agreement is weaker than simulator verification.** My probes passed with an arbitrary comma suffix, a contradictory duplicate row, and no paired block. The action check still accepts any floor or holder, skips absent rows, and can carry a pending check across episodes. It needs episode-scoped action/result pairing and independent post-step object and holder checks. The saved summary totals **59** move checks, while the audit says **46**. [Oracle checker](<scripts/stage2/s0_oracle_check.py:28>) · [s5 oracle output](<docs/roadmap/smoke/s5_oracle.txt>)

## Gates

- **Stage 0 remains open.** All **100 tests passed** locally. The s5 summaries cover dev episodes 369 and 370, report **532 sends and 532 reads** with one post-stop read, and show zero OFF unparsed markers. The OFF rows sum to **1,499 planner-step markers**, while the audit says **1,733**. Still needed are a sound delivery recheck on the actual requests, a final-copy trajectory audit of the failing transitions, and recorded verification of effective config, loaded model, episode/scene/seed pairing, graph fallbacks, and cap/timeout outcomes.
- **Thinking format gate fails.** Gemma `evu_t` has **5/95 cutoffs (5.3%)**, above the under-5% gate. Across arms there are 15 cutoff drops, six skipped talk turns and 18 unparsed log markers. The zero-leak grep covers only a few answer prefixes. The gate still needs action and talk call counts, inspection of returned and parsed outputs, and verified action legality and stopping on the frozen settings. [s5 format output](<docs/roadmap/smoke/s5_format.txt>)

## Verdict

- **Pilot A OFF: hold.** Fix the delivery checker and the tracker’s completion errors, then clear the shared Stage 0 gate on the frozen copies.
- **Pilot B with option B: hold.** Clear the shared gate and verify an unseen-object approach, a move and a handoff against independent simulator state for both roles. Report the oracle comparison as **true-location access plus the approach instruction**. Repeated unseen-object picks, partial observations, and heuristic grounding are known limits.
- **Pilot A ON: hold independently of Pilot B.** Clear the shared gate and rerun the thinking format check. Report any eventual contrast as a decoding-configuration change.

I reviewed saved summaries, checked-in code and local probes. The live Habitat traces were unavailable, and I edited no files.
