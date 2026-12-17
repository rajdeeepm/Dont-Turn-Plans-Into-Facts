# Don't Turn Plans Into Facts

Speech-act-aware belief updates for embodied collaboration (CSE 595, Fall 2026).

An agent that hears "I'll put the cup in the cabinet" should record a partner *intention*,
not a completed relocation. We test whether a typed belief-update layer — LLM message parser +
deterministic update rules — reduces plan-as-fact errors, premature "done" declarations and
redundant work, compared with prompting and belief-revision baselines.

## Layout
```
paper/        acl/ (the paper: main.tex, sec/, figures/, generated/), icml/ + arr/ (old drafts), proposal/, deck/, archive/; src/ + scripts/ make the results figures
docs/         course project description
src/p2f/      sim/ scenarios/ llm/ agents/ belief/ eval/ partnr/
data/         generated scenarios and variants
annotations/  speech-act rubric, double-annotation labels, adjudication
scripts/      vLLM serving, experiment runners, tables/figures
tests/
```

## Class project vs. next steps
The CSE 595 class project is the controlled simulator benchmark, the speech-act-aware belief layer and the PARTNR-Dialog evaluation described in our final report (paper source in `paper/acl/`). Two later additions are **next-steps research for a follow-up paper, not part of the class project**: the commitment-decision benchmark (`src/p2f/decision/`, `scripts/decision/`, `data/decision/`; work in progress, so three of its tests are marked as expected failures) and the scripted PARTNR-Dialog partner (`src/p2f/partnr/partner.py`, `scripts/stage2/partner_*`).

## Start here
Read [`AGENTS.md`](AGENTS.md), then `docs/handoff/`. Results: [`docs/handoff/02_RESULTS.md`](docs/handoff/02_RESULTS.md).
Raw results are in `results/` (`bash scripts/unpack_results.sh`).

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
