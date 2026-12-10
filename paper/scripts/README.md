# Results figures

Every figure is recomputed from the raw model outputs (`outputs/`, from `bash scripts/unpack_results.sh`).
Shared code is in `paper/src/paperfigs/` (loaders, paired bootstrap, style). Output: `paper/acl/figures/results/`,
one `.png` (220 dpi), `.pdf` and `.csv` of the plotted numbers per figure.

```bash
bash paper/scripts/make_results_figures.sh   # all of them (needs the project venv: see docs/handoff/04_RUN_IT.md)
```

| Script | Figure | Data |
|---|---|---|
| `results_1_qa_panel_table.py` | Fig. 1 table: probe error rates, mean of 29 models; also `paper/acl/generated/tab_panel_means.tex` (paper Table 4) | `outputs/*/probes_panel.jsonl` |
| `results_2_failure_sources.py` | Fig. 2: where plain-history failures come from (reasoning on; off as backup) | rollouts joined to probes, same model and item |
| `results_2b_belief_ceiling.py` | Fig. 2b: share of failures fixing beliefs would need to explain our gain (reasoning on; off in the paper) | Fig. 2 counts + Fig. 3 gain |
| `results_3_success_delta.py` | Fig. 3a/3b: task success minus plain history, reasoning off / on | `outputs/<model>/rollouts.jsonl`, `outputs/<model>-think{,-s1}/rollouts_full.jsonl` |

CIs: paired bootstrap over the 70 test base scenarios, 2,000 resamples, seed 0. The QA diagram above the Fig. 1
table and the Fig. 4 episode example are drawn in drawio, not here.

In the paper (`sec/6_results.tex`): Table 4 = panel means; Figure 4 = 3a over 3b; Figure 5 = Fig. 2 over 2b,
reasoning off (matches the RQ3 counts 85/410 and 21/179).
