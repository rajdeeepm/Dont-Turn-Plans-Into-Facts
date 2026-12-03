# Read this first (people and AI agents)

CSE 595 Team 39: **Don't Turn Plans Into Facts**. When a partner says "I'll put the cup in the cabinet", an agent should
record a *plan*, not a moved cup. We test whether language-model agents do that, and whether labeling messages helps.

Read in order:
1. `docs/handoff/01_PROJECT.md`: what we built, how, why, and why it matters
2. `docs/handoff/02_RESULTS.md`: what is true, what is not, and claims we took back
3. `docs/handoff/03_HISTORY.md`: what we tried, what broke, and what we decided
4. `docs/handoff/04_RUN_IT.md`: setup, data, code map, how to reproduce
5. `docs/handoff/05_STATUS.md`: what is done, what is left, deadlines

## Rules
- **Trust `02_RESULTS.md` and `results/verified_numbers.md`.** Old commit messages, `docs/research_plan.md`,
  `paper/arr2027/` and `paper/icml2027/` contain claims that were later found wrong.
- **Re-check before you quote.** `bash scripts/unpack_results.sh && PYTHONPATH=src python scripts/check_claims.py`
- **Report losses with wins.** Always show plain history, advice without labels, and EVU next to our method.
- **Never tune on test data.** Simulator: `split == "test"`. PARTNR-Dialog: episodes 0-149 are test; use 150+ to develop.
- **Do not bias the human labelers.** Do not show annotators `data/natural_dialogue/taxonomy_validation_sample.json`,
  `outputs/partnr_dialog/taxonomy_test.json`, or any model labels before they finish. Agents must not fill in human labels.
- **Never commit** `annotations/item_map.json`, `annotations/sample_ids.txt`, `annotations/export/`, tokens or keys.
- **Shared GPUs:** ask the owner of the account first. Never stop other people's jobs. Never edit a script while it runs.
- **Say how AI was used.** Do not describe planned work as work someone did.
