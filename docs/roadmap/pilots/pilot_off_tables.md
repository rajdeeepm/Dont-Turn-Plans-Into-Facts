# Pilot pilot_s7_off / qwen35_9b: 30 frozen episodes in 3 scenes

| condition | infra failures (of 60 runs) | success % | progress % | loop10 % | endings | delivered lines/ep | cut-offs/ep | no action/ep |
|---|---|---|---|---|---|---|---|---|
| raw | 0 | 90.0 | 93.1 | 28.3 | {'success': 54, 'both Done': 2, 'replanning cap': 4} | 17.9 | 1.32 | 1.07 |
| full_t | 0 | 70.0 | 81.5 | 55.0 | {'success': 42, 'replanning cap': 13, 'step cap': 2, 'both Done': 3} | 18.0 | 0.10 | 0.13 |
| advice_t | 0 | 71.7 | 82.8 | 50.0 | {'success': 43, 'step cap': 5, 'both Done': 2, 'replanning cap': 10} | 17.9 | 0.07 | 0.02 |
| evu_t | 0 | 76.7 | 83.6 | 50.0 | {'success': 46, 'replanning cap': 13, 'step cap': 1} | 18.4 | 1.93 | 4.38 |
| full_t_o | 0 | 73.3 | 84.1 | 38.3 | {'success': 44, 'replanning cap': 12, 'both Done': 4} | 17.9 | 0.85 | 2.33 |
| state_o | 0 | 71.7 | 83.6 | 30.0 | {'success': 43, 'replanning cap': 12, 'both Done': 5} | 19.8 | 1.33 | 1.25 |

| comparison | success difference, points [95% range] | by scene |
|---|---|---|
| full_t minus raw | -20.0 [-31.7, -10.0] worse | 02816756: -14, 02817140: -27, 74226770: -19 |
| advice_t minus raw | -18.3 [-30.0, -8.3] worse | 02816756: -9, 02817140: -18, 74226770: -31 |
| evu_t minus raw | -13.3 [-25.0, -3.3] worse | 02816756: -5, 02817140: -23, 74226770: -12 |
| full_t_o minus raw | -16.7 [-28.3, -5.0] worse | 02816756: -5, 02817140: -23, 74226770: -25 |
| state_o minus raw | -18.3 [-30.0, -6.7] worse | 02816756: -18, 02817140: -14, 74226770: -25 |

# Pilot pilot_s7_off / gemma4_12b: 30 frozen episodes in 3 scenes

| condition | infra failures (of 60 runs) | success % | progress % | loop10 % | endings | delivered lines/ep | cut-offs/ep | no action/ep |
|---|---|---|---|---|---|---|---|---|
| raw | 0 | 86.7 | 91.4 | 28.3 | {'success': 52, 'replanning cap': 6, 'both Done': 2} | 18.2 | 0.02 | 0.03 |
| full_t | 0 | 88.3 | 93.8 | 26.7 | {'success': 53, 'replanning cap': 4, 'both Done': 3} | 18.1 | 0.02 | 0.03 |
| advice_t | 0 | 90.0 | 94.7 | 11.7 | {'success': 54, 'step cap': 1, 'replanning cap': 3, 'both Done': 2} | 18.3 | 0.03 | 0.03 |
| evu_t | 0 | 88.3 | 92.8 | 35.0 | {'success': 53, 'replanning cap': 5, 'both Done': 2} | 18.1 | 0.00 | 0.07 |
| full_t_o | 0 | 90.0 | 94.4 | 23.3 | {'success': 54, 'replanning cap': 3, 'both Done': 3} | 18.2 | 0.00 | 0.00 |
| state_o | 0 | 90.0 | 93.9 | 6.7 | {'success': 54, 'replanning cap': 4, 'both Done': 2} | 18.1 | 0.00 | 0.02 |

| comparison | success difference, points [95% range] | by scene |
|---|---|---|
| full_t minus raw | +1.7 [-8.3, +10.0] no clear difference | 02816756: +5, 02817140: +9, 74226770: -12 |
| advice_t minus raw | +3.3 [-3.3, +10.0] no clear difference | 02816756: +9, 02817140: +5, 74226770: -6 |
| evu_t minus raw | +1.7 [-3.3, +6.7] no clear difference | 02816756: +0, 02817140: +5, 74226770: +0 |
| full_t_o minus raw | +3.3 [+0.0, +8.3] no clear difference | 02816756: +9, 02817140: +0, 74226770: +0 |
| state_o minus raw | +3.3 [-3.3, +10.0] no clear difference | 02816756: +0, 02817140: +9, 74226770: +0 |

