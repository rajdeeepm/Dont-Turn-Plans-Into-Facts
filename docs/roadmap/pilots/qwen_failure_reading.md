# Qwen, thinking off: how the added blocks make it fail (read Dec 6; pilot_s7_off)

Per-episode outcomes: `qwen_off_per_ep.txt` (success, ending, longest identical-action run, chunk). In 18 of 30
episodes `full_t` or `state_o` succeeds in fewer runs than plain history (plain succeeds 2/2 in 17 of them).
Almost every lost run ends at the **replanning cap** with one action repeated 25-44 times.

Three episodes read in full (thinking off, Qwen3.5-9B):
| Episode, arm | What repeats | Why (from the action trace / result) | Kind |
|---|---|---|---|
| 402, `full_t` (both runs fail) | task giver: `Wait` x44 | "My partner is responsible for finding the book and folder ... my role is to move these objects once they are available" -> waits for the partner's plan, although the block says "do not wait idly". The partner meanwhile tries `Pick[folder]` (no instance id) x27 | waiting on a plan + invalid action name |
| 373, `state_o` (both runs fail) | `Place[candle_holder_0, on, shelves_24, next_to, None]` x41 | every result: "Incorrect syntax ... Spatial_constraint was valid, but reference_object was none"; the robot resends the same malformed action; its partner sends the same request x36 | malformed action not repaired from the error text |
| 373, `full_t` | `Navigate[bedroom_2]` x34 / `Navigate[table_53]` x33 | each succeeds; the robots keep going to the same place | no-progress navigation loop |

Reading (tentative, review 09): the lost runs we read end in action-level loops (waiting on a partner's plan, not
repairing a malformed action, repeated navigation) rather than in wrong beliefs about where objects are. This does NOT
establish the bottleneck: the oracle arms also add prompt length, salient rows and the approach hint. This matches the oracle result (`state_o` also loses) and the
thinking-on result (loops in `full_t`: 55% off, 5% on). Three episodes are examples, not a rate: a loop classifier over
all lost runs is the next step if this goes in the paper.
