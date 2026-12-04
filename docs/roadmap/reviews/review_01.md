# Review 01 (GPT 6.2 Sol, high, Codex CLI, read-only), Dec 4 2026: Stage 0 code

Prompt: prompt_01.md

## Verified

- All **73 repository tests passed**. `full-4` fixes the six original regression fixtures, including exact single object and furniture IDs, `both`, location-specific search, unknown locations, guess versus plan, and completion after the object moves.
- I exercised the checked-in LLawCo planner with mocked model calls in **40 role × condition × hook cases**. Valid queued messages reached both prompts once, in order. The talk block appeared only for `full`, `advice`, and `evu` with `P2F_TALK_HOOK=1`. Toggling the hook left both plain-history prompt strings identical. `finish_reason="length"` logged a cutoff and preserved the returned answer.
- The split manifest lists **328 dev episodes and 303 test episodes**, with unique IDs within each split and six disjoint scenes per split. The source datasets and generated gzip files were unavailable locally, so I could verify the manifest’s internal consistency only. No files were modified.

## Bugs

1. **High — The smoke launcher can load a different revision from the one it records.** It sets `PYTHONPATH` to `repo_s0/src`, but the live planner puts `repo/src` first on `sys.path`, while the manifest hashes the former and reads the Git commit from the latter. If the checkouts differ, the manifest can describe a different `FullBelief` from the one running. Model revision, effective config, and dependency pins are also missing from the resume check. `s0_smoke.sh:8`, `roco_planner_comm.py:567–571`, `run_partnr_dialog.py:84–110`
2. **High — Episode selection and resume can silently break pairing.** A mocked chunk expecting `42,47` returned only `42` with `ids_ok=True`. A cached log for the wrong IDs bypassed validation entirely. `--episodes 369` uses offset 369 even though episode 369 is at dev offset 0. The runner checks neither actual scene IDs nor seeds. In a separate in-memory split probe, renumbering an otherwise identical archived episode let its copy into dev. `run_partnr_dialog.py:113–119,160–164,231–246`, `make_splits.py:20–24`
3. **High — Completion and negative evidence can come from the wrong observation.** Replaying an unchanged pre-plan graph row stamped it as newly observed and completed the plan. Removing that row entirely hid its remembered location. Exploring `kitchen_1` produced “not found” for a search in `kitchen_2`, and finding one of two cups still produced “not found.” `full_belief.py:107–114,170–176,185–230`
4. **High — Grounding and replacement still fail beyond the fixtures.** `phone` fails to match `cellphone_0`. One found cup completes `search for all cups` even with another cup explicitly unknown. `cabinet_2 in kitchen_1` satisfies `cabinet_2 in kitchen_9`. An older act arriving late retracts the newer act, and a correction naming `cup_1` leaves the earlier `cup` plan active. `commitments.py:97–121`, `full_belief.py:75–82,124–135,158–168`
5. **High — Termination is still inferred, and counters can mislead.** A gated `Done[]` at the replan cap logged `Done`. The log reader labeled an incomplete metrics block with no stop events `both Done`, and labeled two explicit `Done` events with a count of 51 `replanning cap`. A killed chunk has no per-episode timeout event. Three delivered lines counted as one, the planner’s explicit parse-failure path counted as zero unusable actions, and a graph warning plus its printed copy counted twice. `roco_planner_comm.py:428–442,465–470`, `run_partnr_dialog.py:150–164`, `episode_log.py:17–21,44–68`, `patch_llawco.py:454–459`
6. **Medium — Malformed inputs bypass the intended fallbacks.** A malformed speech event before a valid event left the queue empty. A mocked parser response of `{"acts":[null]}` raised outside the exception handler and emitted no parser-error marker. `roco_planner_comm.py:83–99`, `commitments.py:180–195`

## Missing

The exit criterion still needs a controlled two-episode Habitat run on verified development episodes, with each incoming message matched to both prompt traces and one tracker ingest where applicable. It also needs a manual trajectory check of the intended belief transitions, an audit of ignored graph exceptions, and per-episode records of actual termination triggers and counters. The current smoke script launches conditions but performs none of those checks. `s0_smoke.sh:15–19`, `08_ROADMAP_EXECUTION.md:21–38`, `roadmap.txt:773–791`

## Verdict

**Controlled two-episode smoke test as written: no.** First verify the imported checkout and enforce the exact two development episodes. **Pilot: no.** The controlled smoke and trajectory audit are still outstanding, and the belief and termination bugs can change the comparison.
