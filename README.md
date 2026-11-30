# Don't Turn Plans Into Facts

Speech-act-aware belief updates for embodied collaboration (CSE 595, Fall 2026).

An agent that hears "I'll put the cup in the cabinet" should record a partner *intention*,
not a completed relocation. We test whether a typed belief-update layer — LLM message parser +
deterministic update rules — reduces plan-as-fact errors, premature "done" declarations and
redundant work, compared with prompting and belief-revision baselines.

## Layout
```
paper/        proposal LaTeX + submitted PDF
docs/         course project description
src/p2f/      sim/ scenarios/ llm/ agents/ belief/ eval/ partnr/
data/         generated scenarios and variants
annotations/  speech-act rubric, double-annotation labels, adjudication
scripts/      vLLM serving, experiment runners, tables/figures
tests/
```

## Where things are (status Nov 30, 2026)
| What | Where |
|---|---|
| Course final report (ACL final format) | `paper/final_report.tex` |
| Conference drafts (ARR, ICML) | `paper/arr2027/main.tex`, `paper/icml2027/main.tex` |
| All paper numbers / tables (generated, never typed by hand) | `paper/generated/` |
| Stage 1: controlled benchmark, typed belief layer, baselines | `src/p2f/`, `scripts/run_experiment.py`, `scripts/make_tables.py` |
| 29-config model panel | `scripts/analyze_panel.py` -> `tab_panel.tex` |
| Same-model dissociation (recognized but treated as fact) | `scripts/dissociation.py` -> `tab_dissociation.tex` |
| Counterfactual rescue (exact replays, noise floor) | `scripts/counterfactual_rescue.py` -> `tab_rescue.tex` |
| Stage 2: PARTNR-Dialog (LLawCo) adapter, v5 decision-time checks | `src/p2f/partnr/`, `scripts/stage2/` |
| PARTNR failure taxonomy | `scripts/stage2/failure_taxonomy.py`, `outputs/partnr_dialog/taxonomy_test.json` |
| Human annotation (round 1 scored: kappa 0.98 on acts) | `annotations/`, `scripts/score_annotations.py` |
| Natural-dialogue annotation set (296 real PARTNR messages) | `annotations/natural/`, `data/natural_dialogue/` |

Raw model outputs (`outputs/`, ~350 MB) and the GPU-side PARTNR traces are not in the repo; ask Rajdeep.

## Setup (local, CPU)
```bash
uv venv -p 3.12 .venv && source .venv/bin/activate
uv pip install -e ".[dev]"
pytest
```

## Data
```bash
python scripts/make_data.py --n-bases 100     # -> data/scenarios/{bases,variants}.jsonl + annotation sheets
```
100 procedurally generated base scenarios x 22 valid factor combinations = 2,200 variants
(30 dev bases / 70 test bases; paraphrase families 0-1 for dev, 2-3 for test).
Factors: speech act (report, intention, prediction, request, inference, correction) x whether the
partner's action happened (before / failed / delayed / never / redirected) x what the recipient
observes afterwards (none / confirm / contradict). Gold warranted beliefs follow
`annotations/rubric.md` (implemented in `src/p2f/scenarios/gold.py`).

## Conditions
`raw_history`, `speech_act_prompt`, `tagged_memory`, `evu_prompt`, `coop_rules_prompt`,
`ours` (LLM parser + deterministic update rules), `ours_notype` (ablation: no act labels),
`ours_gold` (gold speech-act records; upper bound). Same planner LLM, history and output format.

## GPU runs (EECS DL machines)
Ask before using a GPU; run inside tmux; keep everything on scratch (`/home` is nearly full).
```bash
# one-time (installs uv, Python 3.12, vLLM into /mnt/brain5/scratch/$USER/cse595_project)
mkdir -p /mnt/brain5/scratch/$USER/cse595_project/logs
bash scripts/setup_dl.sh
# serve (one model per GPU; check nvidia-smi and set MEM to what is free)
GPU=4 PORT=8000 MODEL=Qwen/Qwen2.5-7B-Instruct          MEM=0.5 bash scripts/serve_vllm.sh
GPU=5 PORT=8001 MODEL=meta-llama/Llama-3.1-8B-Instruct MEM=0.5 bash scripts/serve_vllm.sh
# experiments (resumable; results in outputs/<model>/, LLM cache in .cache/)
python scripts/run_experiment.py --model qwen7b  --base-url http://127.0.0.1:8000/v1 --mode probes   --split test
python scripts/run_experiment.py --model qwen7b  --base-url http://127.0.0.1:8000/v1 --mode rollouts --split test
python scripts/analyze.py --models qwen7b,llama8b --split test     # -> outputs/results.md
```

## Annotation (blind, two annotators)
The 50-item stratified sample (2 per factor combination + 6 high-load plan items; the same items for both annotators) is served as a private web page (built by `scripts/make_annotation_page.py`;
the owner shares it with the two annotators as Contributors). Each annotator sees only the recipient's
history, labels every partner message's speech act and the warranted answers, and their labels are
private to them and the owner. Item ids are opaque; `annotations/item_map.json` maps them back to
variants, so annotators should not open it before finishing. After annotation, export the labels
(`labels/<id>/items`) to `annotations/export/` and run `python scripts/score_annotations.py` for
Cohen's kappa, agreement with the rubric gold, and a list of disagreements to adjudicate. The CSV
sheets in `annotations/` are an offline fallback (`scripts/annotation_agreement.py`).

## Milestones
Stage 1 experiments and analysis complete by **Dec 4**; presentation Dec 7; report Dec 16.
