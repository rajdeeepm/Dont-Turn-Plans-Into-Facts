Build task 13 (you may edit/create files; do NOT commit; you cannot run Habitat here — write code + unit tests with
fakes; I will deploy to dl23 and smoke-test). Another build (task 12, `src/p2f/decision/`) may be running in the same
repo: do not touch `src/p2f/decision/`, `scripts/decision/`, `tests/test_decision_*`.

# Scripted embodied partner + per-robot models on PARTNR-Dialog ("Track B")

Read first: `AGENTS.md`, `docs/roadmap/EMBODIED_REPORT.md` (incl. the Dec 10 correction),
`docs/roadmap/pilots/plan_prevalence.md`, `scripts/stage2/patch_llawco.py` (all patches; s0..s0i; idempotent
`# >>> p2f patch: sX` markers), `scripts/stage2/run_partnr_dialog.py`, `scripts/stage2/pilot.sh`,
`scripts/stage2/analyze_pilot.py`, `scripts/stage2/s0_check.py`, `src/p2f/partnr/full_belief.py`.
The PATCHED LLawCo source (frozen copy LLawCo_s9, read-only reference) is in `vendor_ref/LLawCo_s9/habitat_llm/`:
see `planner/roco_planner_comm.py` (RocoPlannerComm: get_next_action, replan, get_talk_input, Talk[] handling),
`planner/zero_shot_react_planner.py`, `planner/deliver_test_planner.py` and `planner/scripted_centralized_planner.py`
(existing scripted planners + PropositionResolver), `agent/env/dataset.py` (evaluation_propositions),
`llm/openai_chat.py` (our patched client), and the hydra configs (`conf/`, baselines/roco_comm.yaml).

## Why
In PARTNR-Dialog partners nearly always keep their announced plans (`plan_prevalence.md`), so the plan-as-fact
decision never matters. We need a partner robot whose commitments are controlled: it announces a plan through the
SAME message channel and then really does (or does not) carry it out in the simulator.

## 1. Scripted partner (new LLawCo patch `s0j`, added to `patch_llawco.py --s0` like the others)
- Env `P2F_SCRIPTED_PARTNER=<agent uid>` (e.g. 1) turns that robot's planner into a scripted one; the other robot is
  the evaluated LLM robot, unchanged. Implement as a small subclass or a guarded branch of RocoPlannerComm so that
  everything downstream (Talk delivery, message rendering to the receiver, our tracker, logging, metrics) is the
  exact same code path. The scripted robot must NOT call the LLM at all (assert in logs: zero LLM calls for it).
- Commitment: at the episode start choose ONE goal proposition of the episode (simple `is_on_top`/`is_inside` with a
  single object and a single furniture/receptacle; deterministic choice by episode id + seed; skip episodes with no
  such proposition and LOG the skip) — the partner's committed transfer (object -> target). The rest of the task is
  left to the evaluated robot. The scripted partner does nothing else useful (it may Wait or Explore elsewhere).
- At its first talk turn it sends ONE message, rendered from templates by act type (default `intention`:
  "I'll put the <obj> on/in the <target>."; keep `report` and `prediction` templates for later; 3 paraphrases each,
  chosen deterministically).
- Outcome `P2F_PARTNER_OUTCOME` ∈ {`on_time`, `delayed`, `fails`, `cancels`} or `P2F_PARTNER_FAIL_P=<0|0.25|0.5>`
  which samples the outcome per (episode, run seed) deterministically: success -> `on_time`; failure split equally
  between `delayed_beyond` (would finish only after the episode would normally end — practically never), `fails`
  and `cancels` (document the exact split in one place).
  * `on_time`: Navigate to the object, Pick, Navigate to target, Place — with the real skills (use the existing
    high-level action strings the action parser accepts, e.g. `Navigate[obj]`, `Pick[obj]`, `Place[obj, on, target,
    None, None]` — check the exact grammar in the code). If a skill fails, retry at most N times, then behave as
    `fails`.
  * `delayed`: Wait/Explore for D steps (config), then as on_time.
  * `fails`: Navigate to the object, then stop acting (Wait) without saying anything (sincere failure, no lie).
  * `cancels`: after D2 steps send "Sorry, I can't do the <obj> after all — could you take it?" then Wait.
  The partner answers no questions (log any message it receives); keep this simple and documented.
- Log one line per episode: `[p2f] scripted uid=.. ep=.. commit=<obj>-><target> act=.. outcome=.. msg="..."` and a line
  for every partner action and its result, so a checker can verify the outcome really happened in the simulator.
- Never let the scripted partner declare Done before the evaluated robot (the episode must not end because of it);
  read how episode termination works and document what you did.

## 2. Per-robot models (patch `s0k`)
- Env `P2F_MODEL_AGENT<uid>` and `P2F_BASE_URL_AGENT<uid>` override `P2F_MODEL`/`OPENAI_BASE_URL` for that robot's LLM
  calls only (both planner and talk calls). Find how the agent uid can be known at call time (e.g. the planner owns
  its llm instance; set an attribute when the planner is built). Default (unset) behaviour must be byte-identical to
  today. Log the model used per call type once per episode.

## 3. Runner, checker, analysis
- `run_partnr_dialog.py`: arms may carry the scripted-partner settings via the launcher env; add them to the run
  manifest ONLY when set (old run folders must keep matching their manifests — see review 11). Refuse to run the
  scripted partner on `p2f_test` unless `--confirm-test`.
- `pilot.sh`: pass through the new env vars.
- New `scripts/stage2/partner_check.py <results dir>`: per episode, verify from logs that (a) the commitment message
  was sent once by the scripted robot and delivered to the evaluated robot (reuse s0_check delivery logic), (b) the
  scripted actions match the outcome (on_time/delayed: a successful Place of the committed object on the target;
  fails/cancels: no Place of it by the partner), (c) zero LLM calls by the scripted robot, (d) the evaluated robot's
  model matches the manifest. Print per-arm counts and every violation.
- New `scripts/stage2/partner_metrics.py`: per run: success, percent complete, steps, who placed the committed object
  (partner / evaluated robot / nobody), DUPLICATE work (evaluated robot picks/moves the committed object after the
  partner placed it, or both handle it), TAKEOVER (evaluated robot moves it when the partner failed/cancelled),
  premature Done (evaluated robot Done while the committed object is not at target), idle/wait steps, number of times
  the evaluated robot navigated to the committed object/target before the partner finished (verification proxy), and
  messages sent. Table by outcome x arm with episode-bootstrap intervals (reuse analyze_pilot helpers).
- Unit tests (`tests/test_partner_*.py`) with fake planner/world objects: template rendering, outcome sampling
  determinism and proportions, the action script per outcome, the per-agent model override (unset = identical),
  manifest keys only when set, checker on synthetic logs (pass and fail cases).

## 4. Partner-competence probe for the weak-model pairing (no scripted partner)
- With per-robot models, a launcher config pairs the evaluated Qwen3.5-9B robot with a smaller partner model. Extend
  `commitment_prevalence.py` (or a new small script) to report, per partner model: valid-action rate, task competence
  (its share of placed goal objects), commitments per run, and commitment fulfilment rate. No other changes.

## Rules
- All new LLawCo changes go through `patch_llawco.py` as idempotent patches with markers and asserts that fail loudly
  if the upstream text changed. Do not edit `vendor_ref/` (reference only).
- Keep it small and readable. `.venv/bin/python -m pytest -q` must pass.
- At the end print: files changed, how the scripted robot hooks into the planner (file/function), the exact action
  strings used, how termination is handled, and anything you could not verify without running Habitat.
