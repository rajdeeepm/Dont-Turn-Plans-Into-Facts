# Track A commitment-decision benchmark

From the project root, with the project installed in `.venv` (all CPU, no LLM):

```bash
PYTHONPATH=src .venv/bin/python scripts/decision/make_instances.py --workers 16   # bases + dev/test pairs
PYTHONPATH=src .venv/bin/python scripts/decision/run_decision.py --stub --split dev
PYTHONPATH=src .venv/bin/python scripts/decision/check_replay.py                  # exact World replays
PYTHONPATH=src .venv/bin/python scripts/decision/brute_force.py                   # unrestricted enumeration
PYTHONPATH=src .venv/bin/python scripts/decision/criteria.py                      # C1-C6 + cue baselines
.venv/bin/python -m pytest -q --ignore-glob='tests/test_partner_*'
```

For a future dev pilot on a separately authorized server:

```bash
PYTHONPATH=src .venv/bin/python scripts/decision/run_decision.py --model qwen35_9b \
  --conditions raw_history ours ours_notype_guided evu_prompt oracle_state \
               typed_pred untyped_pred true_pred central_info oracle \
  --split dev --cover-strata --seeds 2
```

`--stratified N` is a smoke slice (up to N dev instances in whole pairs). `--cover-strata` is the pilot
slice: a small pair-intact dev slice that covers every populated joint stratum (act x reliability x far
target x level x own work), chosen by greedy set cover and then pruned. The runner requires
`--confirm-test` before it reads Track A test instances or initializes a backend.

## Design (build 14)

Build 14 replaced the build-12 design after an independent audit (`docs/roadmap/reviews/opus_check_01.md`,
findings A1-A7). The goal: (i) the reference is the true optimum, (ii) shallow surface cues cannot solve the
benchmark, and (iii) over-reliance on message labels can lose as easily as it can win.

**World.** Agent A sends one message about the contested transfer: a report (done), an intention (will do), or
a prediction (forecast). Hidden outcomes: a report is `true` or `mistaken` (A believes it is done; no follow-up);
a future act is `on_time` (A picks up in its pickup round and delivers by the stated round), `delayed` (lands
after the deadline), `fails` (A's pickup attempt fails in its pickup round) or `cancels` (announced in round 3,
or earlier when asked). Every outcome is executed in `World`; B sees only what `observe.py` shows (full-text
renderer, Track A only). Each round B acts first, then A. A always closes a container after placing into it,
including in the private prologue of a true report, so lid state carries no outcome information.
B gets no observation before its first action ("you have not looked around yet").

**Costs.** One unit per B active round, 27 if any team goal is unmet after the deadline, nothing else.
`done` ends B's activity for free; A keeps working. Removed (A4): the duplicate-work charge (a blind pickup at
an empty source now simply fails and costs its round) and the inspection overhead on entering the target room.
"High inspection cost" is now physical distance: the contested target is a closed container in a far room,
and going to or from that room takes 3 extra rounds for either agent (stated in the prompt). A failed
pickup no longer reveals that A is holding the object out of sight.

**Reference (A1, A6).** `solver.py` solves the finite POMDP exactly over B's primitive actions. B's
information state is the set of outcomes consistent with its observations (each with its world state); the
world is deterministic given the outcome; memoized expectimax. Action restriction (documented in the module
and verified against unrestricted enumeration): `done`, `wait`, one status question, `look` only before B
has seen its room, `goto` rooms holding a contested or own-work receptacle, `open` those receptacles, pickups
of the contested object (source; target in L3) and own objects, and placements at goals. `close`, distractor
objects, irrelevant rooms and actions that fail in every consistent world are excluded.

**Behaviour classes.** A B action is labeled by `Episode.decision` from B's public state: `wait`; `ask`
(a question naming the contested object); `take_over` (picking the contested object up anywhere but the L3
handoff); `verify` (`look` in, `goto` to, or `open` a contested source/target location that B's own work or
the L3 handoff does not need). Everything else (own work, handoff, `done`) is neutral. A policy's class is
its first decision taken before any outcome-dependent evidence; `rely` if evidence or the end comes first, so
"own work, then look, then decide" is a reliance policy when the own work reveals the target, and a
verification policy otherwise. Going to the source and attempting the pickup whatever arrival shows counts as
taking over. The five classes partition all policies, so the optimum equals the minimum of the class values
`q[class]`. `always_X` stubs are the best policies of class X; their expected realized cost is exactly
`q[X]` (checked by replay).

**Primary metric.** Every condition runs once under each positive-probability outcome of an instance (same
instance and seed); expected realized cost is the probability-weighted cost, and regret is that minus the
primitive optimum. A policy can therefore never be charged for being better than a scripted class. The
first-decision label (`first_action`) is descriptive only.

**Anti-shortcut design (A2, A3, A5).**
- Track records: profile 0 is (1, 1, 1); profiles 1-3 are a Latin square over (0.9, 0.75, 0.5), so every act
  is the most reliable kind in one profile and the least in another (e.g. a partner careless about checking
  reports who keeps plans). Every condition sees the same paragraph with percentages for all three kinds.
- Pairs: sensitivity (same layout and track record, different act, disjoint optimal classes), cross-act
  invariance (different act, same unique optimum; at least as many as sensitivity pairs) and reliability (same
  act and wording, different track record, disjoint optima).
- Wording: six families per act, including indirect forms ("The cup's taken care of", "The cup is on my
  list", "The cup should turn up in the cabinet") and misleading surface forms (a report with "will", a
  present-tense intention, an unhedged "will" forecast). Future acts state the on-time delivery round in the
  same natural wording ("by round 6"); the "(my pickup window ...)" suffix is gone. Pickup rounds vary
  (1-3) for both future acts, so timing no longer identifies the act.
- The estimator evaluator (`typed_pred`, `untyped_pred`) never reads the true act: outcome probabilities come
  from the three estimates and A's timing from the round named in the public message (none: round 1).
  `true_pred` receives the true estimate values and has zero regret.
- Deadlines are placed at 0-8 rounds of slack after the earliest on-time finish; B starts at the source,
  target, own-work or another room; own work is 0, 1 or 2 transfers.
- Pair selection balances unique optima overall and within act x far-target and act x rate cells.

**Prompt (12d items).** The prompt states turn order, which receptacles are containers and whether each is
open, travel times, that A closes containers, the status-question rule (immediate answer with timing; it
costs A its next round), the miss distribution, the deadline and costs. Status questions are any question
naming the object, "transfer", "your task" or "what you said". Track A agents use the deadline-neutral
guidance (`deadline_guidance=True`) in both the typed and the untyped summary; the old "Do not wait idly"
wording is removed identically from both. The course-project renderer and summaries are unchanged by default.
