# Full robot method: episodes 250-349 (scripts/stage2/analyze_full.py; plan: docs/handoff/07_FULL_ROBOT_PLAN.md)

| model | method | episodes finished (run 1 / 2) | success % | run 1 / 2 | progress % | out of budget % | stopped early, not done % | crashes |
|---|---|---|---|---|---|---|---|---|
| qwen35_9b | plain | 100 / 100 | 49.5 | 45.0 / 54.0 | 69.5 | 39.5 | 11.0 | 0 |
| qwen35_9b | full | 100 / 100 | 36.5 | 40.0 / 33.0 | 59.5 | 50.5 | 13.0 | 0 |
| qwen35_9b | advice | 99 / 100 | 40.0 | 44.0 / 36.0 | 62.8 | 52.5 | 7.0 | 0 |
| qwen35_9b | evu | 100 / 100 | 22.5 | 23.0 / 22.0 | 40.4 | 75.5 | 2.0 | 0 |
| gemma4_12b | plain | 100 / 100 | 63.0 | 59.0 / 67.0 | 80.0 | 27.0 | 10.0 | 0 |
| gemma4_12b | full | 100 / 100 | 62.0 | 62.0 / 62.0 | 80.7 | 18.5 | 19.5 | 0 |
| gemma4_12b | advice | 100 / 100 | 59.0 | 57.0 / 61.0 | 78.8 | 18.5 | 22.5 | 0 |
| gemma4_12b | evu | 100 / 100 | 67.0 | 65.0 / 69.0 | 81.9 | 22.0 | 11.0 | 0 |

| who | comparison | success difference (points) [95% range] | verdict |
|---|---|---|---|
| both models | full minus plain | -7.0 [-12.5, -1.5] | LOSS |
| both models | full minus advice | -0.3 [-5.5, +4.8] | no clear difference |
| both models | full minus evu | +4.5 [-1.0, +10.2] | no clear difference |
| both models | advice minus plain | -6.8 [-12.0, -1.5] | LOSS |
| both models | evu minus plain | -11.5 [-17.0, -6.0] | LOSS |
| qwen35_9b | full minus plain | -13.0 [-21.5, -4.5] | LOSS |
| qwen35_9b | full minus advice | -3.5 [-12.0, +5.0] | no clear difference |
| qwen35_9b | full minus evu | +14.0 [+5.0, +22.5] | WIN |
| qwen35_9b | advice minus plain | -9.5 [-17.0, -2.0] | LOSS |
| qwen35_9b | evu minus plain | -27.0 [-35.5, -18.5] | LOSS |
| gemma4_12b | full minus plain | -1.0 [-8.0, +6.0] | no clear difference |
| gemma4_12b | full minus advice | +3.0 [-3.0, +9.0] | no clear difference |
| gemma4_12b | full minus evu | -5.0 [-12.0, +2.0] | no clear difference |
| gemma4_12b | advice minus plain | -4.0 [-12.0, +4.0] | no clear difference |
| gemma4_12b | evu minus plain | +4.0 [-3.0, +11.0] | no clear difference |

Task progress, both models: full minus plain -4.7 [-8.7, -0.6], LOSS
