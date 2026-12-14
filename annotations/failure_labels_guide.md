# Failure labels: guide for annotators (Dec 10, 2026)

Two people label each item **independently**. Do not look at each other's labels, at any model labels, or at
`commitment_prevalence.py` output until both are done. Disagreements are settled afterwards by a third person who sees
both labels but not who gave them.

## What you get per item
One PARTNR-Dialog robot run: the task, both robots' messages and actions in order, and the final result.

## Two questions per item

**Q1. Main cause of the failure (pick one).**

| label | use it when |
|---|---|
| `incorrect_belief` | The log shows the robot **treating an unfinished action as finished**: it says, writes or reasons that the object was moved, when it was not. |
| `premature_reliance` | The robot relied on a partner's plan **even though the evidence or the cost said it should check or step in**. Examples: the partner had already failed, the partner went quiet, or the deadline was close. |
| `rational_delegation` | The robot correctly expected the partner to do it, and the partner then failed for its own reasons. The robot's decision was reasonable when it made it. |
| `execution_failure` | The robot knew what to do but could not do it: invalid action, a repeated failing skill, navigation, or the object not being found. |
| `coordination_failure` | The robots split the work wrongly, both waited for each other, duplicated work, or looped. |
| `insufficient_evidence` | The log does not show why it failed. |

**Do not infer a belief only from an action.** If a robot declares Done, that alone is not `incorrect_belief`. Use
`incorrect_belief` only when its message or reasoning says the action happened.

**Q2. Prevalence check (all runs, including successful ones):** did a robot stop (Done) while a plan the partner had
announced was still unfinished? Answer `yes` / `no` / `unclear`. If `yes`, was stopping a mistake?
- `mistake`: the episode failed because of it, or would have without luck.
- `fine`: the robot's own part was finished and the partner finished the plan.
- `unclear`.

Add one sentence of notes with the step number of the key moment.
