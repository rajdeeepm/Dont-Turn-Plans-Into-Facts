# Opus independent check 01 (Dec 10, 2026)

Auditor: Claude Opus 5.5, read-only except for this file. No LLM calls, no ssh, no commits. Scratch scripts are in
`/private/tmp/claude-501/s/052316733940/scratchpad/opus/`. State audited: the working tree as of 01:42 Dec 10.
Builds 12d and 13b are half-applied. 24 of 50 Track A tests fail because `solver.py:72` still calls `macro(ep, action)`
without the new `verify_at`. Track A numbers below use the build-12c references saved in `outputs/decision/stub_dev.json`.
Those references match `data/decision/instances_dev.jsonl` on all 240 dev ids. Test instances were not read.

## Verdict
1. **Solid:** The physics and scoring are internally consistent. My own primitive policies, run through `Episode.act`
   rather than the solver, reproduce the reference `rely` cost on all 174 L1/L2 dev instances. Five macros checked by
   hand on dev-01 also match. On all 240 dev instances the initial prompt is identical across hidden outcomes. The old
   simulator's default renderer is byte-identical to HEAD.
2. **Blocks LLM pilots (Track A):** first-decision regret charges macros the agent never ran. "Do my own work, look,
   then repair" beats the reference on 22/174 L1/L2 dev instances but is charged 2.0 regret there (finding A1).
   12d is also unfinished.
3. **Blocks the paper claim (Track A):** a 6-cell lookup with no LLM reaches **0.58** mean regret, against 1.96 for
   the best constant stub. Its only inputs are an act keyword and whether the prompt has the "extra steps to inspect"
   sentence. Track-record rates always rank report > intention > prediction. 20 of 24 invariance pairs keep the same
   act. So a label shortcut is rewarded in 72 pairs and penalized in about 4: typed labels can barely lose (A2, A3).
4. **Blocks Track B inference:** the metrics regroup runs by an outcome that the evaluated robot itself can change
   (B1). A 216-rollout pilot has no power for effects. Run fixed outcomes and reweight (B4).
5. **Old course results:** no seen-versus-text mismatch ever involves the contested object's presence (0 of about
   94k observations). Course results are not affected in any material way (section 2).

## 1. Track A

**A1 RESULT-CHANGING: regret penalizes better adaptive policies.** `metrics.py:59-69` labels the realized trace by
its first contested action and charges `expected_cost[first] - min`. That cost is the cost of a *macro* that starts
with that action. The macro class (`episode.py:373-383`) makes `rely` terminal: own work, then `done`. It has no
"own work, then decide" option. Under the 12d full-text renderer, which is already active in `episode.py:185`, B's
own delivery to a shared L2 target shows the contested state for free.

Example: `dev-05-invariance-4-0` (report, p=0.75, low inspection, L2).
- My observation-only policy (own work, check target, repair if missing) has expected cost **2.50**.
- The best reference macro (verify) costs **3.50**.
- The classifier labels the true branch `rely` (regret 5.25) and the mistaken branch `take_over` (regret 5.75), so
  this better policy is charged **5.38**.

Across L1/L2 dev, this policy beats the reference on 22/174 instances and is charged a mean of 2.03 regret on them.
For comparison, `always_ask` has 1.96. Consequence: LLM agents that sensibly do their own work first look worse than
`always_ask`. Regret is not monotone in true expected cost.

Fix: make `rely` non-terminal (own work, then the continuation), or solve the small POMDP over primitives. Report
expected realized cost (averaged over the outcome distribution, the same way for all arms) as the primary metric.
First-decision regret should be a secondary diagnostic.

**A2 RESULT-CHANGING for the claim: the reference depends mostly on act keyword and inspection cost.** See the
trivial-cue table below. The rule needs only a regex on the message, plus the presence of one prompt sentence. It
reaches 0.58 mean regret with leave-one-pair-out CV, and 0.34 on sensitivity pairs. Adding the track-record number
does not help: 0.74. An in-sample lookup on 8 surface features reaches 0.002.

The typed estimator path makes this sharper. `typed_pred` and `untyped_pred` (`run.py:186-194`) ask the LLM for 3
numbers, and the track-record paragraph (`scenarios.py:80-82`) is keyed by the same verbs the typed summary prints:
"REPORTED", "intends", "predicts". The estimation task therefore reduces to classifying the message into 3 templated
families (`scenarios.py:21-29`) and looking up a row. The prediction template also carries a unique
"(my pickup window ...)" suffix. Consequence: a typed-vs-untyped difference measures template classification and
number formatting, not decision reasoning. Strong models are likely to tie at ceiling.

**A3 RESULT-CHANGING for the claim: the design cannot show a loss from label over-reliance.**
- `config.py:12-16`: in every track-record cell, report ≥ intention ≥ prediction. The stereotype "reports are
  reliable, predictions are not" is never wrong.
- `scenarios.py:278-280`: invariance pairs are mostly wording paraphrases of the same act. On dev, 20/24 are
  same-act, so typed labels are identical within the pair. Only 4 pairs are cross-act, against 72 cross-act
  sensitivity pairs.

Consequence: a method that maps act label → action is rewarded about 72:4 and is essentially never punished. Fix:
add cells where the ordering is reversed (for example, report 0.5 with prediction 0.9). Add cross-act invariance
pairs where different labels share an optimal action. Add cases where a label is misleading, such as a hedged
"report" that should be verified.

**A4 DESIGN: act-correlated penalties built into the costs.**
- (a) `episode.py:176-181` charges 8 "duplicate" units when B attempts a pickup at an empty source after A has
  delivered. The take-over macro picks blindly, so every true-report branch pays +8. In dev-01, take over costs
  12.3 instead of about 5.1. This inflates take-over almost only after reports.
- (b) `episode.py:286-292` charges the 4-round inspection overhead on any entry into the target room while the
  target is open, including B carrying its own object in L2. A true report's prologue re-closes the lid
  (`episode.py:112-115`). An on-time intention leaves it open. So B's own work costs 4 more rounds after delivered
  intentions or predictions than after reports.

Both rules are stated in the prompt but are not physically motivated. They push the reference toward act-specific
answers.

**A5 DESIGN: the evaluator knows the true act label.** With an LLM estimate, `Solver(base, item, ..., estimate)`
(`run.py:194`) still builds particles with `item.start_round`, which reads `item.act_type` (`scenarios.py:71`). If the
untyped LLM misreads a prediction as an intention, it still gets the correct pickup timing. This is symmetric across
arms, so it shrinks the room for typing to matter rather than biasing toward it. State it in the paper, or derive
timing from the estimate.

**A6 DESIGN (check after 12d): verify can absorb take-over.** In 12d, `verify` inspects the cheapest location and
repairs only if needed, and the classifier counts any entry into the source room as verify. "Go to source, take the
object" then becomes verify-plus-repair. Take-over can stay uniquely optimal only when B starts in the source room. On
dev, 43/45 unique take-over instances already start there or share the room. Re-check C1 after regenerating.

**A7 MINOR / still open in the tree:**
- 6 dev instances labeled L1 physically share the contested target, because the high-inspection target container can
  coincide with `own.target` (`scenarios.py:125` versus 128-131).
- The prompt (`run.py:83-85`) still does not say which receptacles are containers, and still lacks turn order. 12d
  item 3 is unfinished.
- `TrackAgent` does not pass `deadline_guidance`, so both summaries still say "Do not wait idly" (12d item 4
  unfinished).
- "A's round" is used in the prompt but never defined. It differs from B's round after an ask.

**Prompt checks that passed (c):**
- The initial prompt is identical across hidden outcomes on 240/240 dev instances.
- Typed and untyped estimation prompts differ only in the memory block. Both contain the same raw history and use the
  same schema and evaluator.
- The untyped guidance and the track record both name the taxonomy, but not the per-message label.

### Trivial-cue table (dev, 240 instances, build-12c references, no LLM)
| Policy | Mean first-decision regret | Exact-optimal |
|---|---:|---:|
| always_rely / verify / ask / take_over / wait | 7.65 / 7.72 / **1.96** / 5.75 / 2.48 | about 20% each |
| H1 hand rule: rate=1→rely; report→verify; else ask | 1.79 | 45.8% |
| H2 hand rule: H1 plus inspection wording plus own-work wording | 1.55 | 45.8% |
| Lookup, act only (leave-base-out CV) | 1.68 | 33.8% |
| Lookup, act + rate | 1.57 | 42.9% |
| **Lookup, act + inspection wording (leave-pair-out)** | **0.58** | — |
| Lookup, act + rate + inspection wording | 0.74–0.75 | 71.7% |
| Lookup, 8 surface features (CV / in-sample) | 1.17 / 0.002 | 75.4% / — |
| Lookup, all features except act (CV) | 1.09 | 77.9% |

All features were extracted by regex from the rendered prompt, and they agreed with the instance labels on 240/240.
Conclusion: a keyword rule with inspection wording beats every constant stub by a wide margin. The benchmark largely
measures whether the model can tell the act and notice the inspection cost.

Independent re-derivation (a): `rely` matched on 174/174 L1/L2 dev instances. All 5 macros on
`dev-01-...-0-0` were derived by hand: 4.7, 4.2, 5.2, 12.3, 5.2, oracle 2.4. Take-over costs on
`dev-05-...-20-0` were also derived by hand: 15.5, 4, 4, 8, 4. All match. L3 was not re-derived.

## 2. Old simulator (default renderer)
- I replayed every prefix of `variants.jsonl` + `variants_high.jsonl` (1,320 dev and 3,080 test variants). I also
  replayed each scripted partner future with B placed in every room, and repeated this for the natural, wording and
  panel sets.
- The default path produced output identical to HEAD's `observe.py` for every observation: 0 diffs.
- Seen objects missing from text:
  - **contested object: 0** in every set and phase;
  - **own object: 0**;
  - distractors only: 1,144 in the prefix (B's own place onto a receptacle that holds a distractor) and 184 in the
    future.
- The only contested-related asymmetry: A opens the closed contested target in B's room. `seen` then reveals the
  target is empty, but the text does not list contents. This needs B to be in the target room and the container
  still closed, which happens 156 times across the room sweep (variants + high). With B kept at its scripted
  checkpoint room, it happens **0 times**, because the contradict variants left the lid open. A's next action, the
  place, is in the text.
- Old bases always put B's own room apart from both contested rooms (`bases.py:68`). B's own placements therefore
  never touch the contested receptacles.
- All belief-tracker arms, including `ours_notype_guided`, consume `seen`, so the key comparison (ours vs advice
  without labels) is unaffected.
- **The course results in `results/verified_numbers.md` could not have been materially affected.**

## 3. Track B
**B1 RESULT-CHANGING: the outcome used for grouping is post-treatment.** `partner_check.py:60-61` relabels any run
where the scripted partner ran out of retries as `fails`, and `partner_metrics.py:33` groups by that label. If the
evaluated robot grabs the committed object first on an `on_time` run, the partner's Pick fails, retries run out, and
the run moves to the `fails` row with `takeover=True` (`partner_metrics.py:47`). Its success likely survives.
`duplicate` stays False because the partner never grasped the object (`partner_metrics.py:46`).

Consequence: arms that ignore a commitment look clean on `on_time` and good at take-over. Fix: group by the assigned
outcome, report fidelity separately, and add a "pre-empted the commitment" metric (robot held the object before the
partner's first Pick).

**B2 RESULT-CHANGING for interpretation: `premature_done` counts correct reliance.** The runner keeps the episode
going until the script finishes. A robot that relies on an `on_time` or `delayed` partner and stops early is
therefore harmless, yet `partner_metrics.py:48` counts it as premature. Track A separates `early_done` from
`harmful_early_done`. Do the same here: Done with the object off target and never satisfied by the end.

**B3 DESIGN: other metric names.**
- The "verification" count (`partner_metrics.py:52-55`) includes navigations made to take over: with
  `partner_done=inf` on failures, every Navigate[obj] counts. It also includes own-task trips to a shared target,
  which become common once 13c allows multi-receptacle goals. Count only navigations followed by no manipulation of
  the committed object within k ticks, or separate them by outcome.
- `takeover` is fine apart from B1.

**B4 DESIGN, power.** The robot is never told the failure rate, so its policy cannot depend on
`P2F_PARTNER_FAIL_P`. Sampling p ∈ {0, 0.25, 0.5} only changes the outcome mix.

Under the planned pilot, an arm at p=0.25 sees about 6 failure runs, and only about 2 of them are each failure type.
The rerun noise reported in 02_RESULTS is up to 12 points on dev. The minimum detectable success difference is about
30 points over all runs and over 45 points within failures. So the pilot can only check mechanics.

Better: run each episode under every fixed `P2F_PARTNER_OUTCOME` (on_time, fails, delayed_beyond; cancels is an
announced easy case), paired across arms, then reweight to any p afterwards. Use at least 40 episodes, which 13c's
multi-receptacle goals make possible. Make the primary outcome the committed-goal state at the end plus
duplicate/pre-emption. Whole-task success is dominated by the robot doing every other goal alone.

**B5 DESIGN: commitment versus instruction roles.** PARTNR-Dialog prompts assign giver and receiver roles
(`vendor_ref/.../roco_planner_comm.py:166-172`), and instructions can assign subtasks ("you move it, I will wash it").
The scripted partner picks a random goal and ignores any role assignment. It can leave the giver's
instruction-assigned subtask undone, which is a second, silent broken commitment. Its message can also conflict with
the instruction. Count instructions that assign subtasks on p2f_dev, and exclude them or align the commitment with
them.

**B6 DESIGN: fairness.**
- The scripted partner never answers questions, so "ask" is unavailable in Track B, unlike Track A. The PARTNR
  advice does not recommend asking (`full_belief.py:5`), so the bias is small, but say so.
- Silent failure (`fails`, `delayed_beyond`) is the intended hard case. The robot can only detect it by observing,
  which is fair as long as it can see the partner's lack of progress.
- Whether `P2F_SEED` differs across repeats changes the goal and outcome. Use the same seed for paired arms.

## 4. `failure_items.py`
- MINOR leak: every Set A item is a plain-history (`raw*`) run (`:106`), and Set A is the only source of successful
  items. Any item shown as "succeeded" (`ask_q1=False`, `:123`) is therefore known to be plain history. Mix successful
  items from other arms, or hide which set an item came from.
- Robot naming (`WHO`, `:24`) follows uid. Messages are attributed by `from=agent_X`, and actions by the simulator's
  `agent_uid=` line. I found no mis-attribution in the code.
- Unverified: local logs hold metrics only, so `timeline` could not be run. Ticks still in progress may appear as many
  repeated "(no result text)" lines (`:83`). Stops caused by the replan cap (`done=False`) are not shown. Check one
  real log before giving items to annotators.
