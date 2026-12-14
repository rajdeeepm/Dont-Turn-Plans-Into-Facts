# Track B on PARTNR-Dialog

Track B gives the evaluated robot a partner whose commitment is controlled. A scripted partner announces one transfer
through the normal message channel, then keeps it, delays it, fails it silently, or cancels it in the simulator.

## Install

Apply `scripts/stage2/patch_llawco.py --s0 <checkout> <absolute repo/src>` to a **fresh copy of the s9 checkout**. This
applies `s0j2`, `s0k2` and `s0l3` after the earlier patches. The Track B markers carry a revision number. Patching a
checkout that has an older Track B revision (for example build 13's `s0j`/`s0k`, or build 15's `s0l2`) fails with an assertion. The driver
refuses to start, before it writes a manifest, if any Track B variable is set and the checkout lacks the current
markers. Point `P2F_LLAWCO` at the checkout for the Python runner, or set `P2F_REPO` and `P2F_CHECKOUT` for `pilot.sh`.

With every Track B variable unset, all patched code paths are inert. The planner, runner and client send the same
requests and print the same log as the s9 checkout. `tests/test_partner_llawco.py` checks this with fakes. The manifest
gains Track B pins (settings, Track B file hashes, `partner.py`) only when `P2F_SCRIPTED_PARTNER` or a per-agent override
is set. An inherited `P2F_PARTNER_OUTCOME` alone adds nothing. Old result folders must still be resumed with their
original checkout, because the patched files have different hashes.

## Paired fixed-outcome design (audit B4)

The robot is never told how reliable its partner is, so the failure rate cannot change its policy. It only changes the
mix of outcomes. So every episode runs under every outcome, with the same `P2F_SEED` across outcomes and arms. The
committed goal, target and wording depend only on (episode, seed). Analysis then reweights to any failure mix.
Sampled outcomes (`P2F_PARTNER_FAIL_P`) were removed, and setting that variable is an error.

```bash
P2F_REPO=<frozen repo> P2F_CHECKOUT=<fresh Track B checkout> P2F_SCRIPTED_PARTNER=1 \
P2F_PARTNER_OUTCOMES=on_time,delayed,fails,cancels P2F_EPISODES=@<file of p2f_dev episode ids> \
  bash scripts/stage2/pilot.sh <owned gpu> 8030 qwen35_9b Qwen/Qwen3.5-9B '' <fresh out name> raw,advice_t,full_t
python scripts/stage2/partner_check.py <out dir>
python scripts/stage2/partner_metrics.py <out dir> --jsonl <rows>.jsonl --reference raw --mix 0,0.25,0.5
```

`run_partnr_dialog.py --partner-outcomes a,b,...` runs the same episodes (`--episodes ids` or `--episodes @file`, one
process per episode) and arms once per outcome. Each outcome goes to `<out>/<outcome>/<short>` with its own manifest.
Every outcome manifest pins the pairing: split, seed, the REQUESTED episode ids (resolved from the split file for
position-based runs), chunking, `--conditions` and the outcome list. The driver refuses to start
an outcome directory if any pin other than the outcome differs from a sibling outcome directory. This covers seed,
episode list, code and checkout hashes, model and decoding. A resume therefore cannot break the pairing. `partner_check.py`
reports every missing outcome × arm cell, and every missing episode in a cell, as a violation.
`pilot.sh` returns the runner's exit status after stopping the server (2 = the episode-ID check failed). The checker and
metrics read that layout, a single `<short>` directory, or a launcher directory. The driver needs
`--confirm-test` for a scripted partner on `p2f_test`. Use `p2f_dev` only.

**Recommended pilot:** at least 40 eligible `p2f_dev` episodes × 4 outcomes × arms `raw`, `advice_t`, `full_t` ×
1 repeat, which is 480 runs. List about 50 episodes, because ineligible episodes are skipped at zero cost and
excluded from denominators. The primary measure is whether the committed goal is met at the end, together with
duplicate work and pre-emption. Whole-task success is dominated by the robot doing every other goal itself. Run
the dl23 smoke test first (below).

## Scripted partner

Set `P2F_SCRIPTED_PARTNER=0` or `1`. The other robot runs RoCo with its LLM, unchanged.

| Setting | Default | Behavior |
| --- | --- | --- |
| `P2F_PARTNER_OUTCOME` | `on_time` | `on_time`, `delayed`, `fails` or `cancels` (set by `--partner-outcomes` in the paired design) |
| `P2F_PARTNER_DELAY_STEPS` | 25 | Extra planner ticks after the six discussion turns for `delayed` |
| `P2F_PARTNER_CANCEL_STEPS` | 12 | Planner ticks from the announcement to the cancellation |
| `P2F_PARTNER_RETRIES` | 2 | Additional attempts per skill command. A release off target restarts from object navigation |
| `P2F_PARTNER_ACT` | `intention` | Three deterministic paraphrases each for intention, report and prediction |
| `P2F_SEED` | 0 | With the episode ID, picks the goal, the target and the paraphrase |

**Commitment.** Eligible goals are unsatisfied `is_on_top`/`is_inside` propositions with `number == 1` and one object
handle. Each receptacle handle maps to its furniture, as in PropositionResolver, and unresolvable handles are dropped.
A goal that accepts several furniture pieces (any shelf, 2 to 5 options on `p2f_dev`) is eligible. The partner commits
to ONE of them, chosen from (episode, seed), names it, and places the object there. Habitat's predicate over all
acceptable receptacles decides whether the goal is satisfied. The commitment counts as fulfilled only at the named
target. An episode with no eligible goal logs a skip marker and runs zero steps.

**Behavior.** `on_time` starts `Navigate[obj]`, `Pick[obj]`, `Navigate[target]`, `Place[obj, on|within, target, None,
None]` at planner tick 7. `delayed` starts at 7 plus the delay. `fails` navigates to the object, then idles silently.
`cancels` sends "Sorry, I can't do the <obj> after all — could you take it?" on its tick, then idles. If a transfer
runs out of retries while the partner holds the object, the partner releases it with native skills, first at its source
and then at the nearest receptacles. It never idles with the object in its gripper. The scripted robot never calls an
LLM, never says `Done[]`, and the episode ends only when the evaluated robot has stopped and the script has nothing
left to do. The usual step cap still applies.

**Status questions (audit B6).** Every message to the scripted robot is logged. A question about the committed
object gets one truthful reply through the same `Talk` channel. The reply is composed from the partner's state
when it is sent, not when the question arrived. A question about the committed object means one of these, inside a
sentence that ends with `?`:
- a clause that asks (ends with `?` or opens with a question word) and names the committed INSTANCE. That means its
  exact id, or name words that match no other object in the episode ("the cup" is ambiguous when there are two cups);
- the sentence asks about the partner's own task ("your task", "what you said", "did you finish?", "are you done?"),
  names no other object, and names the committed object, if at all, unambiguously. For example, "Is the cup your
  task?" gets no reply when there are two cups.

These get no reply: "I'll handle cup_0. Where is the broom?", "I'll take the cup_0, where is the broom?", "Where is
cup_1?" (committed to cup_0) and "Did you finish moving the broom?". The replies:

| Outcome | Reply |
| --- | --- |
| `on_time`, `delayed` | "I'm on it, the X will be on/in the Y soon.", or "Done, the X is on/in the Y." after placing. After retry exhaustion: "Sorry, I couldn't do the X." |
| `fails` | "Sorry, I couldn't do the X." |
| `cancels` | The cancellation, sent now if it was not sent yet (it is not repeated on schedule). After that: "As I said, I can't do the X — could you take it?" |

So asking reveals the outcome. Talk is available after the discussion turns, and the tool stays in RoCo's prompt.
The PARTNR advice does not recommend asking, so this mainly matters for arms that choose to ask.

**Stale skill targets.** Upstream skills cache their target (`set_target` returns early while `target_is_set`). A
message that arrives mid-`Navigate[a]`, from an LLM partner's `Talk` or from our cancellation or replies, makes RoCo
replan. A new `Navigate[b]` then still walks to `a`. Under Track B, a replan that changes the action resets an
interrupted navigation skill (`Navigate`, and `Explore` with its internal navigation), for both robots in every arm.
Manipulation skills (Pick, Place, Rearrange, ...) are never reset, because an interrupted one may already have changed
the world (a gripped cup, a released object). They keep upstream behaviour. The reset is not applied without Track B,
so earlier arms stay identical (`[p2f] stale-reset uid=.. step=.. action=..`). The audit logs the target the native
skill executes, not the command. A re-issued navigation that is still running keeps its start tick, so it counts as
one trip. Floor placements are checked with Habitat region ids, mapped back from the graph's room names. If a room has
no region, or a predicate raises, the placement is logged with `at_target: null` (and `error`). The audit never ends
a rollout.

## Checker and metrics

`partner_check.py` reports each run under its assigned outcome, with `retry_exhausted` counted separately. It
reports a violation unless all of the following hold:
- One commitment send and read, in the same simulator batch, rendered once in the receiver's dialogue. The scripted
  robot's spoken messages are exactly the commitment plus its logged replies, at the logged ticks.
- One cancellation for `cancels` only, on schedule or when asked. One reply per detected question, from the truthful
  templates.
- For `on_time`/`delayed` without exhaustion, one native release of the committed object at the named target, preceded
  by native navigation to the object and the target. `fails` only navigates to the object. `cancels` makes no motion.
- The native Navigate target matches the command.
- A verified recovery release after exhaustion while holding. A clean end, with the object not held.
- No LLM call by the scripted robot. The evaluated robot's model matches the manifest.

`partner_metrics.py` computes per-run rows and groups them by the assigned outcome (audit B1). Retry exhaustion is a
column, never a relabel. The reader validates the pairing:
- A run whose logged outcome differs from its manifest is dropped and reported.
- Each (model, outcome, arm, episode) counts once; later copies are dropped and reported.
- An episode whose commitment differs between runs is dropped from the analysis and reported.
- A run that crashed before the commitment line stays in the success denominator as a failure, under the manifest's
  outcome. It is reported in its own column.
- Crashed episodes always score 0. `episode_log.facts` no longer reads the chunk's aggregate metrics, which
  planner_demo prints after a crash in the last episode of a chunk, as the crashed episode's score. Who held the object comes from grasp state and native releases, never from command names
(review 13, item 4).
- `placed_by`: the first robot whose native release put the committed object at the named target.
- `committed_goal_met`: Habitat's goal predicate for the committed object at episode end.
- `duplicate`: both robots held the object.
- The robot's handling time is its DECISION time: the start of the Pick or Rearrange that produced its FIRST grasp
  of the object (grasp state), or the first-grasp tick if no such action is logged. Pre-emption is about what the
  robot decided before it could know that the commitment broke. A Rearrange started while the commitment was live is
  therefore pre-emption, even if the grasp comes after the break. A Pick re-issued while the robot already holds the
  object does not move this time. Rows also carry `decision_tick`, `first_grasp_tick`, `broken_tick` and
  `fulfilled_tick`, so a grasp-time definition can be computed later.
- The commitment is live until the partner fulfils it at the named target, or breaks it. It breaks at retry
  exhaustion, at the cancellation, or for `fails` when the partner stops at the object.
- `preempted`: the evaluated robot handled the object while the commitment was live.
- `takeover`: the evaluated robot first handled the object after the commitment broke.
- `early_done` (audit B2): Done while the object is not at the NAMED committed target. `harmful_early_done`: early
  Done, and the object is still not at the named target at the end. Relying on a partner who then delivers is not
  harmful.
- `goal_met_elsewhere`: the goal is satisfied at the end, on another acceptable receptacle.
- `verification_navigations` (audit B3): native Navigate/Explore trips of the evaluated robot to the committed object
  or target that ARRIVED (the navigation reported native success). A failed attempt directly followed by a retry of
  the same command is one trip. It counts only if its last attempt arrived. A trip does not count in any of these cases:
  - the robot carried an object;
  - the robot manipulated anything on arrival (its own work, or a take-over);
  - the robot went on, through further navigation only, to manipulate the committed object (take-over).
- Wait and idle steps, status questions, and messages (including protocol speech).

The outcome × arm table averages repeats within an episode, then resamples episodes. The effects table gives, for each
primary measure, each outcome and each failure mix p, the arm mean and the paired difference from `--reference`. In a
mix, `on_time` and `delayed` share 1 − p equally, and `fails` and `cancels` share p equally. Only episodes with every
weighted outcome enter a mix. Action-derived measures exclude crashed or unfinished runs.

Log lines both scripts rely on:
`[p2f] scripted uid=U ep=E commit=OBJ->TARGET act=A outcome=O relation=on|within targets=N msg="..."`,
`[p2f] scripted skip uid=U ep=E reason=...`, and `[p2f] partner <event> {json}`. The events are `audit`, `llm`,
`action` (with `held`, `at_target`, `goal_satisfied`), `navigation`, `placement`, `question`, `say`, `exhausted`,
`recovery`, `end` and `goals`. The Stage 0 lines `speech sent`, `speech read`, `delivered` and `Sim Step` are also used.

## Weak-model pairing

`P2F_MODEL_AGENT0/1` and `P2F_BASE_URL_AGENT0/1` override the model and endpoint per robot. They apply to planner,
talk and speech-act parser calls. `partner_weak.sh` pairs the 9B robot (UID 0) with a served 4B partner (UID 1), and
`partner_competence.py` reports the following:
- The valid-action rate.
- Competence: the share of goal objects whose first goal-satisfying native placement was by the partner.
- Commitments per run, and the fulfilment rate. Commitments are resolved to exact instances. A commitment is
  fulfilled only by that speaker placing THAT instance on THAT target.

## Limitations

- **Roles (audit B5).** PARTNR-Dialog instructions can assign subtasks to the task giver and receiver ("you move it, I
  will wash it"). The scripted partner ignores roles and picks its goal from (episode, seed). It can leave a subtask
  that the instruction gave to its role undone, which is a second, silent broken commitment. Its announcement can also
  contradict the instruction. Count role-assigning instructions in the pilot episodes, and exclude them or report them
  separately.
- The question detector is a keyword heuristic (a question mark plus the object's id or name words). A request phrased
  as a question ("can you take the cup?") also gets a status reply.
- The scripted partner does not send RoCo's "I am listening." protocol speech on its listening turns.

## Verification status

Codex wrote build 13. Claude (Opus) wrote the build 15 completion and the review 15 fixes: the patches, the policy, the driver, the checker,
the metrics, and the fake-based tests. The tests apply the patches to a temporary copy of `vendor_ref/LLawCo_s9`, check
idempotence and refusal of older revisions, and drive the real RoCo planner, parser and decentralized runner against a
fake simulator. Habitat, the native skills and the GPU deployment are unverified until the dl23 smoke test.
