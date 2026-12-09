
# Pilot pilot_s9_A / qwen35_9b: 30 frozen episodes in 3 scenes

| condition | infra failures (of 60 runs) | success % | progress % | loop10 % | endings | delivered lines/ep | cut-offs/ep | no action/ep |
|---|---|---|---|---|---|---|---|---|
| raw | 0 | 81.7 | 88.3 | 21.7 | {'success': 49, 'both Done': 7, 'replanning cap': 4} | 18.0 | 0.18 | 0.23 |
| full_t | 0 | 80.0 | 86.1 | 35.0 | {'success': 48, 'replanning cap': 9, 'both Done': 3} | 18.2 | 1.12 | 1.57 |
| state_o_m_n | 0 | 78.3 | 85.6 | 53.3 | {'success': 47, 'replanning cap': 12, 'both Done': 1} | 19.2 | 0.25 | 1.08 |

| comparison | success difference, points [95% range] | by scene |
|---|---|---|
| full_t minus raw | -1.7 [-8.3, +5.0] no clear difference | 02816756: +5, 02817140: +0, 74226770: -12 |
| state_o_m_n minus raw | -3.3 [-13.3, +8.3] no clear difference | 02816756: +5, 02817140: -5, 74226770: -12 |

# Pilot pilot_s9_B / qwen35_9b: 30 frozen episodes in 3 scenes

| condition | infra failures (of 60 runs) | success % | progress % | loop10 % | endings | delivered lines/ep | cut-offs/ep | no action/ep |
|---|---|---|---|---|---|---|---|---|
| raw | 0 | 76.7 | 85.8 | 15.0 | {'success': 46, 'both Done': 11, 'replanning cap': 3} | 18.1 | 0.38 | 0.57 |
| full_t | 0 | 76.7 | 85.6 | 33.3 | {'success': 46, 'replanning cap': 10, 'both Done': 4} | 18.1 | 0.85 | 1.45 |
| state_o_m_n | 0 | 75.0 | 84.9 | 30.0 | {'success': 45, 'replanning cap': 10, 'step cap': 1, 'both Done': 4} | 18.0 | 0.22 | 0.75 |

| comparison | success difference, points [95% range] | by scene |
|---|---|---|
| full_t minus raw | +0.0 [-10.0, +11.7] no clear difference | 02816756: -5, 02817140: +9, 74226770: -6 |
| state_o_m_n minus raw | -1.7 [-11.7, +8.3] no clear difference | 02816756: +9, 02817140: +5, 74226770: -25 |

# Pilot pilot_s9_C / qwen35_9b: 30 frozen episodes in 3 scenes

| condition | infra failures (of 60 runs) | success % | progress % | loop10 % | endings | delivered lines/ep | cut-offs/ep | no action/ep |
|---|---|---|---|---|---|---|---|---|
| raw | 0 | 83.3 | 88.3 | 10.0 | {'success': 50, 'replanning cap': 4, 'both Done': 6} | 12.2 | 5.00 | 4.12 |
| full_t | 0 | 90.0 | 92.8 | 13.3 | {'success': 54, 'replanning cap': 4, 'both Done': 2} | 11.7 | 5.42 | 4.42 |
| state_o_m_n | 0 | 88.3 | 92.8 | 11.7 | {'success': 53, 'replanning cap': 5, 'both Done': 2} | 11.6 | 7.27 | 8.05 |

| comparison | success difference, points [95% range] | by scene |
|---|---|---|
| full_t minus raw | +6.7 [+0.0, +15.0] no clear difference | 02816756: +0, 02817140: +18, 74226770: +0 |
| state_o_m_n minus raw | +5.0 [-3.3, +15.0] no clear difference | 02816756: +5, 02817140: +9, 74226770: +0 |

# Pilot pilot_s9_D / qwen35_9b: 30 frozen episodes in 3 scenes

| condition | infra failures (of 60 runs) | success % | progress % | loop10 % | endings | delivered lines/ep | cut-offs/ep | no action/ep |
|---|---|---|---|---|---|---|---|---|
| raw | 0 | 85.0 | 90.6 | 13.3 | {'success': 51, 'replanning cap': 5, 'both Done': 4} | 17.1 | 0.78 | 0.68 |
| full_t | 0 | 93.3 | 95.6 | 5.0 | {'success': 56, 'replanning cap': 2, 'both Done': 2} | 16.9 | 0.68 | 0.30 |
| state_o_m_n | 0 | 88.3 | 91.7 | 5.0 | {'success': 53, 'replanning cap': 5, 'both Done': 2} | 17.1 | 1.37 | 1.90 |

| comparison | success difference, points [95% range] | by scene |
|---|---|---|
| full_t minus raw | +8.3 [+0.0, +18.3] no clear difference | 02816756: +9, 02817140: +9, 74226770: +6 |
| state_o_m_n minus raw | +3.3 [-6.7, +13.3] no clear difference | 02816756: +5, 02817140: +0, 74226770: +6 |

## interactions (change in [arm minus raw] between configs)
A -> B, full_t minus raw:
- thinking off: -1.7 [-8.3, +5.0] no clear difference
- thinking on: +0.0 [-10.0, +11.7] no clear difference
- interaction: +1.7 [-10.0, +13.3] no clear difference
A -> B, state_o_m_n minus raw:
- thinking off: -3.3 [-13.3, +8.3] no clear difference
- thinking on: -1.7 [-11.7, +8.3] no clear difference
- interaction: +1.7 [-11.7, +15.0] no clear difference
A -> C, full_t minus raw:
- thinking off: -1.7 [-8.3, +5.0] no clear difference
- thinking on: +6.7 [+0.0, +15.0] no clear difference
- interaction: +8.3 [+0.0, +18.3] no clear difference
A -> C, state_o_m_n minus raw:
- thinking off: -3.3 [-13.3, +8.3] no clear difference
- thinking on: +5.0 [-3.3, +15.0] no clear difference
- interaction: +8.3 [-5.0, +23.3] no clear difference
B -> D, full_t minus raw:
- thinking off: +0.0 [-10.0, +11.7] no clear difference
- thinking on: +8.3 [+0.0, +18.3] no clear difference
- interaction: +8.3 [-3.3, +20.0] no clear difference
B -> D, state_o_m_n minus raw:
- thinking off: -1.7 [-11.7, +8.3] no clear difference
- thinking on: +3.3 [-6.7, +13.3] no clear difference
- interaction: +5.0 [-8.3, +20.0] no clear difference
C -> D, full_t minus raw:
- thinking off: +6.7 [+0.0, +15.0] no clear difference
- thinking on: +8.3 [+0.0, +18.3] no clear difference
- interaction: +1.7 [-6.7, +11.7] no clear difference
C -> D, state_o_m_n minus raw:
- thinking off: +5.0 [-3.3, +15.0] no clear difference
- thinking on: +3.3 [-6.7, +13.3] no clear difference
- interaction: -1.7 [-11.7, +6.7] no clear difference
