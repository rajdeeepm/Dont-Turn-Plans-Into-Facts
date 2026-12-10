# Run it

## Set up (no GPU)
```bash
uv venv -p 3.12 .venv && source .venv/bin/activate && uv pip install -e ".[dev]"
pytest                                  # all tests should pass
bash scripts/unpack_results.sh          # raw results, about 350 MB
PYTHONPATH=src python scripts/check_claims.py
```

## Where things are
| What | Where |
|---|---|
| Simulator, scenarios, scoring | `src/p2f/sim`, `src/p2f/scenarios`, `src/p2f/eval` |
| Our layer | `src/p2f/belief` (parser, rules, summary), `src/p2f/agents` |
| Robot adapter and checks | `src/p2f/partnr/adapter.py` (v4), `commitments.py` (v5.2) |
| Scenario data | `data/scenarios` |
| Real robot messages | `data/natural_dialogue` |
| Raw results | `results/raw_results.tar.xz`, unpacks to `outputs/` |
| Tables and numbers for the paper | `paper/acl/generated` (made by scripts; never edit by hand) |
| Report, slides | `paper/acl/main.tex` (sections in `paper/acl/sec/`), `paper/deck/` (edit `make_deck.js`, then rebuild) |
| Human labeling | `annotations/` (rubric, pages) |

## Rebuild tables
`make_tables.py` (main), `analyze_panel.py`, `analyze_thinking.py`, `analyze_natural.py`, `analyze_tracker.py`,
`dissociation.py`, `counterfactual_rescue.py`, `stage2/analyze_enacttom.py`, `stage2/analyze_partnr_dialog.py`,
`stage2/confirm_macros.py`, `stage2/taxonomy_macros.py`, `score_annotations.py`. Run with `PYTHONPATH=src`.
Some read per-run logs that are only on lab storage.
Compile: `cd paper/acl && tectonic -X compile main.tex`. The slides need Node packages: pptxgenjs, react, react-dom,
react-icons and sharp, plus a theme helper from the PowerPoint skill (`PPTX_SKILL`).

## New model runs (GPU)
```bash
GPU=0 PORT=8000 MODEL=Qwen/Qwen3.5-9B bash scripts/serve_vllm.sh
python scripts/run_experiment.py --model qwen35_9b --base-url http://127.0.0.1:8000/v1 --mode rollouts --split test
# thinking on:
python scripts/run_experiment.py --model qwen35_9b --base-url http://127.0.0.1:8000/v1 --mode rollouts --split test \
    --thinking --limit 300 --conditions ours_notype_guided
```
These match the flags used for the existing thinking runs (`scripts/recover_dl23.sh`). Runs resume. Use `--cache-tag NAME`
for a true rerun; otherwise saved answers are replayed.

## Lab machines: lessons
- Ask before using a GPU. Use tmux. Set `OMP_NUM_THREADS=6 MKL_NUM_THREADS=6`. Keep files on scratch, not `/home`.
- dl21/23/26 have 96 GB GPUs and share scratch; dl20 does not mount it. Machines go down often, so runs must resume.
- dl21 lacks `libOpenGL.so.0` for Habitat; see `P2F_SYS_GL` in `scripts/stage2/run_partnr_dialog.py`.
- Never use `pkill -f` over ssh. Never overwrite a script that is running.

## Only on lab storage, not in this repo
PARTNR and EnactToM step-by-step logs, the patched LLawCo/Habitat install, model weights, tracker checkpoints.
Rebuild with `scripts/stage2/setup_*.sh`, `restore_partnr_dialog.py`, `patch_*.py`.
