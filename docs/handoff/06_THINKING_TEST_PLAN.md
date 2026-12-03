# Thinking-on test: plan written before the results (Dec 3, 2026)

**Question:** with thinking on, does our layer beat the same advice without labels?

- Models: Qwen3.5-9B and Gemma-4-12B. Episodes: all 1,540 test episodes. Two random seeds (0 and 1), fresh answers.
- Settings match the Nov 18-19 thinking runs: sampling at 0.6, top-p 0.95, 12,288-token limit, message parser not thinking.
- First: plain history, advice without labels (`ours_notype_guided`), our layer, EVU, speech-act prompt.
  Then, if time allows: tagged memory, cooperation rules, memory only.
- **Main number:** our layer minus advice without labels, task success, per model. Seeds are averaged per episode.
  95% range from a bootstrap over base scenarios.
- WIN or LOSS only if the range excludes zero; otherwise "no reliable difference".
- **Not a fresh sample:** 300 of these test episodes were already used in November. We report all 1,540, and the 1,240
  not used before, separately.
- We report every result, including losses. No method changes after seeing results. Numbers lock Saturday night, Dec 5.
- If a run does not finish, we say so and report only episodes that every compared method finished.
