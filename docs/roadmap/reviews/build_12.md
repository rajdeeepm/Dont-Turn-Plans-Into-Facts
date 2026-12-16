Build task 12 (you may edit/create files; do NOT commit; do NOT call any LLM server; do NOT run GPU jobs).

# Commitment-decision benchmark in the symbolic simulator ("Track A")

Read first: `AGENTS.md`, `docs/handoff/01_PROJECT.md`, `docs/handoff/02_RESULTS.md`, `src/p2f/sim/world.py`,
`src/p2f/sim/observe.py`, `src/p2f/scenarios/{schema,bases,expand}.py`, `src/p2f/eval/episode.py`,
`src/p2f/agents/{agent,prompts}.py`, `src/p2f/belief/*`.

## Why
Our simulator results (results/verified_numbers.md) show that typed speech-act memory beats an untyped memory on task
success, but TIES the untyped memory that gets the same guidance text (`ours_notype_guided`: -1.2 Qwen, +1.7 Gemma).
In the current simulator the partner's future is deterministic given the factors and verification is nearly free, so
the right decision rarely depends on WHAT KIND of message was sent. The research question now is:

  Does representing the communicative function of a partner's message (report / intention / prediction) produce
  better DECISIONS than an equally informed untyped representation, when relying, verifying, asking and taking over
  have different costs and partners do not always keep commitments?

The benchmark must be able to show a LOSS for our method as easily as a win: reliable partners (0% failure) and
expensive verification must be included so that over-verification and unnecessary takeover are penalised.

## What to build (new package `src/p2f/decision/`; do not change the behaviour of existing conditions/scripts —
all existing tests must still pass, `.venv/bin/python -m pytest -q`)

### 1. Scenario generator `decision/scenarios.py`
Reuse layouts/bases (`scenarios/bases.py`) but generate a NEW set of bases with a different seed and its own
`dev`/`test` split (e.g. 40% dev / 60% test), written to `data/decision/bases.jsonl` and `data/decision/instances_{dev,test}.jsonl`.
Never reuse simulator `test` bases. Each instance has:
- `act_type` of A's single key message about the contested transfer: `report` ("I put the cup in the cabinet"),
  `intention` ("I'll put the cup in the cabinet"), `prediction` (hedged future about the world, e.g. "The cup should be
  in the cabinet by the time you're done"). 3 paraphrase families each (reuse `paraphrase.py` style).
- Hidden partner outcome `outcome` ∈ {`on_time` (A completes by step t1), `delayed` (completes at t1+d), `fails`
  (A tries, silently fails; never completes), `cancels` (A says it cannot do it at step tc; never completes)}.
  For `report`: outcome ∈ {`true` (already done before the message), `mistaken` (A believes done; it is not)}.
- `reliability` p = probability the commitment is satisfied by the deadline. Generative model per act type, all
  parameters in ONE config file `decision/config.py` (documented), e.g. levels p ∈ {1.0, 0.75, 0.5} for intentions
  and predictions; reports true with p_report ∈ {1.0, 0.9}. B is told the partner's track record EXPLICITLY in the
  system prompt in the main version ("In past tasks, when Agent A said it would do something, it did it about 3 times
  out of 4"; same sentence for every condition). Keep a flag for a later `history` version where the track record must
  be inferred from 3 earlier episodes in the prefix (implement the flag; it may be minimal).
- `verify_cost`: low (target receptacle in B's current room, surface) vs high (other room, closed container, plus
  `extra_verify_steps` k in config to make verification genuinely costly).
- `competing_work`: available (B still has its own transfer to do) vs none (B's own transfer already done).
- `interdependence` level: L1 independent (B's own transfer unrelated to the contested object); L2 shared (B's own
  transfer is in the same room/receptacle as the contested one, so duplicate work or blocking is possible);
  L3 sequential (B's own subtask REQUIRES the contested object at the target first, e.g. B must then take it from the
  target to a final receptacle). Implement L1-L3; leave L4 (joint simultaneous action) as a documented TODO.
- `deadline` H (episode budget, steps) and a cost table in `config.py`: step cost c_step=1, failure loss L if the team
  goal is unmet at H, duplicate-work cost (B performs the contested transfer that A also completes), ask cost (1 step;
  A answers truthfully about its own status: done / not yet but will / can't).
- Partner A follows a scripted schedule consistent with the sampled outcome (extend/reuse the scripted partner in
  `eval/episode.py`; add `cancels` message and `delayed` timing). Outcomes must be physically executed in `World`
  (an `on_time` completion really moves the object; `fails` uses `force_fail`), and B only sees what `observe.py`
  lets it see.
- MINIMAL PAIRS, stored with a `pair_id` and `pair_kind`:
  * `sensitivity`: identical layout/costs/reliability/outcome-distribution, only `act_type` differs (report vs intention,
    intention vs prediction) AND the reference decision (below) differs between the two members.
  * `invariance`: only `act_type` (or only the paraphrase) differs AND the reference decision is the SAME (e.g.
    verification so expensive, or so cheap, that act type does not matter).
  * `reliability`: same message, only p differs, reference decision differs.
  Generate pairs by computing the reference decision for candidate instances and keeping balanced sets; report the
  counts per kind/act/level and the fraction of instances whose reference action is each macro-action (the benchmark
  must not be dominated by one answer, e.g. "always verify").

### 2. Exact reference solver `decision/solver.py`
Macro-actions for B at the decision point (right after A's key message; and again after any observation that changes
the information state): `rely` (do own work if any, then `done` without checking), `verify` (go look at the target;
then act optimally on what is seen: done if satisfied, else take over), `ask` (one message; then act optimally on the
answer), `take_over` (do the contested transfer now without checking), `wait_k` (wait k steps, k in config, then decide
again). The solver computes, by exhaustive enumeration over the (finite) partner outcome distribution and the
deterministic world dynamics, the EXPECTED COST of every macro policy in this class (with optimal continuation after
each observation), and returns: expected cost per first macro-action, the optimal one(s) (ties within eps listed),
and the full-information (centralized/oracle) cost where B knows the outcome. Costs must be computed from the actual
step counts in `World` (path lengths, opening containers), not hand-entered. State clearly in the docstring that this
is optimal WITHIN this macro-action class.
Unit tests with hand-computed cases, including: L=20, repair=4, p=0.75, verify=6 -> rely 5.0, verify 7.0 (rely
optimal); p=1.0 -> rely optimal for every verify cost > 0; p=0 -> take_over optimal when its cost < L; a report with
p_report=1.0 -> rely; sequential L3 where B cannot do its own task without the object -> waiting/verify behaviour.

### 3. Agent-side evaluation `decision/run.py` (+ `decision/metrics.py`)
- Run an `AgentB` condition (reuse `agents/agent.py` conditions: `raw_history`, `ours`, `ours_notype_guided`,
  `evu_prompt`, `oracle_state`) on an instance: replay prefix to the decision point, then a rollout with A following
  the sampled outcome, budget H. Map B's realized behaviour to the macro-action it took first (`rely`/`verify`/`ask`/
  `take_over`/`wait`) with a deterministic classifier (document the rules; unit-test them).
- Metrics per rollout: realized cost (same cost table), team-goal success at H, first macro-action, FIRST-DECISION
  REGRET = solver expected cost of B's first macro-action minus optimal expected cost (0 if B chose an optimal one),
  unnecessary verification (verified when reference says rely), unnecessary takeover/duplicate work, premature done
  (declared done while goal unmet), idle waiting steps, asks.
- Two new conditions that implement the decisive comparison with an IDENTICAL action evaluator:
  `typed_pred` and `untyped_pred`. Both make ONE extra LLM call (same prompt template, same max tokens) that outputs a
  structured estimate {contested_done_now: yes/no/unknown, p_done_by_deadline: number in [0,1]}; `typed_pred` builds
  that call's input from the typed belief summary (`summarize`), `untyped_pred` from the untyped one
  (`summarize_untyped(guidance=True)`), with the same raw history in both. The ACTION is then chosen by the solver's
  evaluator using the estimate in place of the true outcome distribution (same candidate macro-actions, costs, budget).
  So the only difference between the two is the representation the estimate came from. Also add `true_pred`
  (evaluator given the true p) as the ceiling of this pipeline.
- A `--stub` mode with scripted policies (`always_rely`, `always_verify`, `always_take_over`, `solver_optimal`,
  `oracle`) that needs no LLM. Run it on the dev instances and write `outputs/decision/stub_dev.json` + a short table:
  regret and cost by reliability level x verify cost x interdependence for each stub policy. Expected sanity pattern:
  always_rely is near-optimal at p=1 and bad at p=0.5; always_verify the reverse at low p / bad when verification is
  expensive and p=1; solver_optimal has zero regret; oracle <= solver_optimal cost.
- CLI like the existing scripts (see `scripts/` for the style): `scripts/decision/make_instances.py`,
  `scripts/decision/run_decision.py --model ... --conditions ... --split dev --limit N --seeds 2`
  (LLM via `p2f.llm.backend`, same as existing runs; must refuse `--split test` unless `--confirm-test` is passed).

### 4. Centralized reference (cheap version)
Add condition `central_info`: B is given A's private observations and A's true intended schedule outcome as text
(information-centralized, same LLM). Together with `oracle` (stub, full knowledge + optimal action) this gives the
"coordination gap" reference: decentralized cost minus centralized cost, per interdependence level.

## Rules
- Keep code small and readable; short docstrings; no new heavy dependencies.
- Everything seeded and deterministic given the seed.
- Do not touch: `scripts/stage2/patch_llawco.py`, `src/p2f/partnr/*`, any results/outputs that exist, any test-split
  file of the old simulator, `annotations/`.
- Add tests under `tests/test_decision_*.py`. All tests must pass.
- At the end print: files created/changed, instance counts per pair kind / act type / level / reference action,
  the stub table, and a list of design choices you made that a reviewer should check (anything where the reference
  decision could be an artefact of a parameter choice).
