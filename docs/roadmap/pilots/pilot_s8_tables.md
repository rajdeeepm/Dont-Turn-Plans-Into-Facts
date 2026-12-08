# Pilot view_s8 / qwen35_9b: 30 frozen episodes in 3 scenes

| condition | infra failures (of 60 runs) | success % | progress % | loop10 % | endings | delivered lines/ep | cut-offs/ep | no action/ep |
|---|---|---|---|---|---|---|---|---|
| raw | 0 | 85.0 | 90.6 | 23.3 | {'success': 51, 'replanning cap': 5, 'both Done': 4} | 18.0 | 1.53 | 1.07 |
| true_o | 0 | 75.0 | 83.5 | 35.0 | {'success': 45, 'replanning cap': 13, 'both Done': 2} | 21.2 | 0.83 | 2.07 |
| truenh_o | 0 | 73.3 | 85.3 | 30.0 | {'success': 44, 'replanning cap': 13, 'both Done': 3} | 18.5 | 0.15 | 0.15 |
| mask_o | 0 | 68.3 | 82.2 | 68.3 | {'success': 41, 'step cap': 5, 'replanning cap': 14} | 17.9 | 0.18 | 0.18 |
| masknh_o | 0 | 73.3 | 81.7 | 63.3 | {'success': 44, 'replanning cap': 14, 'step cap': 2} | 17.9 | 0.90 | 0.20 |

| comparison | success difference, points [95% range] | by scene |
|---|---|---|
| true_o minus raw | -10.0 [-21.7, +1.7] no clear difference | 02816756: -23, 02817140: +9, 74226770: -19 |
| truenh_o minus raw | -11.7 [-23.3, -1.7] worse | 02816756: -18, 02817140: -9, 74226770: -6 |
| mask_o minus raw | -16.7 [-25.0, -8.3] worse | 02816756: -14, 02817140: -18, 74226770: -19 |
| masknh_o minus raw | -11.7 [-21.7, -3.3] worse | 02816756: -9, 02817140: -14, 74226770: -12 |

## true vs withheld
|---|---|---|
| true_o minus mask_o | +6.7 [-8.3, +21.7] no clear difference | 02816756: -9, 02817140: +27, 74226770: +0 |
| truenh_o minus masknh_o | +0.0 [-15.0, +15.0] no clear difference | 02816756: -9, 02817140: +5, 74226770: +6 |
## no hint vs hint
| truenh_o minus true_o | -1.7 [-16.7, +13.3] no clear difference | 02816756: +5, 02817140: -18, 74226770: +12 |
| masknh_o minus mask_o | +5.0 [-5.0, +15.0] no clear difference | 02816756: +5, 02817140: +5, 74226770: +6 |
