# Pilot pilot_s7_on / qwen35_9b: 30 frozen episodes in 3 scenes

| condition | infra failures (of 60 runs) | success % | progress % | loop10 % | endings | delivered lines/ep | cut-offs/ep | no action/ep |
|---|---|---|---|---|---|---|---|---|
| raw | 0 | 86.7 | 92.2 | 11.7 | {'success': 52, 'replanning cap': 1, 'both Done': 7} | 17.5 | 0.60 | 0.53 |
| full_t | 0 | 88.3 | 92.8 | 5.0 | {'success': 53, 'both Done': 6, 'replanning cap': 1} | 17.3 | 0.70 | 0.63 |
| advice_t | 0 | 85.0 | 89.4 | 0.0 | {'success': 51, 'step cap': 1, 'replanning cap': 2, 'both Done': 6} | 17.5 | 0.55 | 0.60 |
| evu_t | 0 | 88.3 | 92.8 | 0.0 | {'success': 53, 'replanning cap': 3, 'both Done': 4} | 17.9 | 1.28 | 2.38 |

| comparison | success difference, points [95% range] | by scene |
|---|---|---|
| full_t minus raw | +1.7 [-5.0, +8.3] no clear difference | 02816756: +9, 02817140: +0, 74226770: -6 |
| advice_t minus raw | -1.7 [-8.3, +5.0] no clear difference | 02816756: -5, 02817140: +0, 74226770: +0 |
| evu_t minus raw | +1.7 [-3.3, +6.7] no clear difference | 02816756: +0, 02817140: +5, 74226770: +0 |


- thinking off: -20.0 [-31.7, -10.0] worse
- thinking on: +1.7 [-5.0, +8.3] no clear difference
- interaction: +21.7 [+10.0, +35.0] better

- thinking off: -18.3 [-30.0, -8.3] worse
- thinking on: -1.7 [-8.3, +5.0] no clear difference
- interaction: +16.7 [+3.3, +31.7] better

- thinking off: -13.3 [-25.0, -3.3] worse
- thinking on: +1.7 [-3.3, +6.7] no clear difference
- interaction: +15.0 [+3.3, +30.0] better

# Pilot pilot_s7_on / gemma4_12b: 30 frozen episodes in 3 scenes

| condition | infra failures (of 60 runs) | success % | progress % | loop10 % | endings | delivered lines/ep | cut-offs/ep | no action/ep |
|---|---|---|---|---|---|---|---|---|
| raw | 0 | 91.7 | 95.0 | 15.0 | {'success': 55, 'replanning cap': 3, 'both Done': 2} | 17.7 | 1.97 | 3.50 |
| full_t | 0 | 91.7 | 96.1 | 11.7 | {'success': 55, 'replanning cap': 4, 'both Done': 1} | 17.6 | 1.90 | 3.43 |
| advice_t | 0 | 93.3 | 96.7 | 8.3 | {'success': 56, 'replanning cap': 2, 'both Done': 2} | 17.5 | 2.65 | 4.77 |
| evu_t | 0 | 91.7 | 95.0 | 25.0 | {'success': 55, 'replanning cap': 3, 'both Done': 2} | 16.4 | 4.40 | 7.03 |

| comparison | success difference, points [95% range] | by scene |
|---|---|---|
| full_t minus raw | +0.0 [-5.0, +5.0] no clear difference | 02816756: +5, 02817140: +0, 74226770: -6 |
| advice_t minus raw | +1.7 [+0.0, +5.0] no clear difference | 02816756: +5, 02817140: +0, 74226770: +0 |
| evu_t minus raw | +0.0 [+0.0, +0.0] no clear difference | 02816756: +0, 02817140: +0, 74226770: +0 |


- thinking off: +1.7 [-8.3, +10.0] no clear difference
- thinking on: +0.0 [-5.0, +5.0] no clear difference
- interaction: -1.7 [-10.0, +8.3] no clear difference

- thinking off: +3.3 [-3.3, +10.0] no clear difference
- thinking on: +1.7 [+0.0, +5.0] no clear difference
- interaction: -1.7 [-6.7, +3.3] no clear difference

- thinking off: +1.7 [-3.3, +6.7] no clear difference
- thinking on: +0.0 [+0.0, +0.0] no clear difference
- interaction: -1.7 [-6.7, +3.3] no clear difference

