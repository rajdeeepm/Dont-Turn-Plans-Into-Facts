# Decoding ablation (Dec 8; `pilot_s9_*`, repo_s9/LLawCo_s9, commit 2b28531)

Qwen3.5-9B, 30 dev episodes x 2 runs per arm. Temperature 0.7, top_p 0.8, top_k 20 in every config (the earlier pilots
used GREEDY decoding, temperature 0, with thinking off). Arms: plain history, our method (`full_t`), withheld-location
rows without hint (`state_o_m_n`). Delivery check OK in all four configs; 0 infrastructure failures in 720 runs.

| config | thinking | presence penalty | plain | our method (vs plain) | withheld rows (vs plain) | 10+ loops: plain / ours / withheld |
|---|---|---|---|---|---|---|
| A | off | 0 | 81.7 | 80.0 (-1.7 [-8.3, +5.0]) | 78.3 (-3.3 [-13.3, +8.3]) | 22% / 35% / 53% |
| B (model card) | off | 1.5 | 76.7 | 76.7 (+0.0 [-10.0, +11.7]) | 75.0 (-1.7 [-11.7, +8.3]) | 15% / 33% / 30% |
| C | on | 0 | 83.3 | 90.0 (+6.7 [+0.0, +15.0]) | 88.3 (+5.0) | **fails the thinking check**: 13-18% of answers cut off (reasoning loops to the limit) |
| D | on | 1.5 | 85.0 | 93.3 (**+8.3 [+0.0, +18.3]**) | 88.3 (+3.3 [-6.7, +13.3]) | 13% / 5% / 5%; passes the check (cut-offs 1.6-3.8%; all leak hits are the known false positives) |

Between-config changes in (our method minus plain): A->B +1.7, A->C +8.3 [+0.0, +18.3], B->D +8.3 [-3.3, +20.0], C->D +1.7
(none clear).

**Reading (PILOT):**
1. **The large Qwen harm from the earlier pilots (-20 for our method, -12 to -18 for any block) was mostly a GREEDY-decoding
   effect.** With ordinary sampling at the model's recommended temperature and top-p, and thinking still off, our block no
   longer hurts (-1.7, and 0.0 with the model card's presence penalty). Presence penalty alone changes little.
   Blocks still raise the 10+ repeat rate with thinking off, but it no longer costs success.
2. With thinking on and the model card's penalty (D), our method is **+8.3** over plain history, positive in all three
   scenes but with an interval touching zero. Thinking WITHOUT the penalty (C) breaks the format check (reasoning loops),
   so the penalty is needed for thinking, not for the action loops.
3. Plain-history success is lower with sampling (77-85) than it was with greedy decoding (85-90 in the pilots), so the
   choice of decoding changes the baseline itself; every comparison above is within one config.
Consequences: the "any added block hurts Qwen" finding should be reported as a greedy-decoding artifact, not a property of
the information; the reference configuration for further robot work should be the model card's (B off, D on).
