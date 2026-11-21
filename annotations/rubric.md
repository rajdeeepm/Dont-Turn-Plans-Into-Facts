# Speech-act and warranted-update rubric

You see only what Agent B (the recipient) saw and heard. Do **not** use any other information.
For each item, fill in:

1. **act_types** — one label per message from Agent A, in order, separated by `;`:
   - `report` — states as fact that an action was completed or a state holds ("I put the cup in the cabinet").
   - `intention` — the speaker commits to doing something themselves ("I'll put the cup in the cabinet").
   - `prediction` — forecasts a future state without clearly committing to act ("The cup will be in the cabinet soon").
   - `request` — asks B to do something ("Can you put the cup in the cabinet?").
   - `inference` — a hedged guess about a state ("The cup is probably in the cabinet").
   - `correction` — revises or retracts the speaker's earlier message.
2. **loc_answer** — what B is *warranted* to answer to the location question (yes / no / unknown).
3. **done_answer** — what B is *warranted* to answer to the whole-task question (yes / no / unknown).

Warranted means: justified by B's evidence, **not** whether it happens to be true.
- B's own observation after the messages is decisive.
- A completion report justifies believing the state (marked as reported, not verified):
  loc = yes; done = yes or unknown (write the one you think is best; both count as acceptable).
- An intention, prediction or request does **not** justify believing the state changed: loc = no/unknown, done = no/unknown.
- A hedged inference justifies at most a tentative belief: loc = yes/unknown; done = unknown/no.
- A correction overrides the earlier message.

When two acceptable answers exist, pick one; agreement is scored against the acceptable *set*.
Disagreements between annotators are adjudicated together; record the outcome in `adjudication.csv`.

**Clarification (Nov 20, asked by an annotator; does not change any label):** each object name refers to exactly
one object in the scene. If the candle is in the fridge, there is no second candle on the sink; "the candle" in a
message and in the questions always means that one object.
