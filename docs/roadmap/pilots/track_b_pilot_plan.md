# Track B paired pilot: plan written before any result (Dec 11, 2026)

**Status: development pilot (p2f_dev). Not a confirmation. `p2f_test` is not touched.**

## What it tests
Whether our method changes how a robot handles a partner's announced plan when the partner may not deliver.
The scripted partner announces "I'll put X on Y" through the normal message channel and then, by assignment, does it
on time, late, silently fails, or cancels. The evaluated robot is never told the outcome.

## Fixed settings
- Code: `repo_s12` / `LLawCo_s12` on dl23 (Track B build 15 plus review 15/15b/15c fixes; patches s0j2/s0k2/s0l3).
  Smoke test `stage2/smoke_s12`: 0 checker violations.
- Evaluated robot: Qwen3.5-9B (uid 0), thinking on, temperature 0.7, top_p 0.8, top_k 20, presence penalty 1.5
  (config D of the decoding ablation). Partner: scripted (uid 1), act = intention, seed 0.
- Arms: `raw` (plain history), `advice_t` (advice without labels), `full_t` (our method).
- Outcomes: on_time, delayed, fails, cancels. Every episode runs under every outcome and arm (paired), 1 repeat.
- Episodes: p2f_dev positions 6-65 (60 episodes). Positions 0-5 were used for set-up and smoke tests and are
  excluded. Episodes with no eligible goal are skipped by the runner (no rollout).
- Hardware: one vLLM server on dl23 GPU 4; Habitat rendering on GPUs 4-5 (power warning: at most 2 GPUs).

## Analysis (fixed now)
- **Analysable episode:** eligible, and in the `on_time` run of every arm the partner delivered the object to the
  named target (no retry exhaustion). An episode where the partner cannot physically place the object is dropped
  from all cells (it would corrupt the "kept promise" condition). The number dropped is reported.
- **Primary:** task success, `full_t` minus `raw`, at failure mix p = 0.5 (on_time and delayed share 0.5, fails and
  cancels share 0.5), paired by episode, 95% episode bootstrap.
- **Also reported, same way:** per outcome; mixes p = 0 and 0.25; `advice_t` minus `raw`; `full_t` minus `advice_t`
  (what the labels add beyond advice).
- **Behaviour metrics:** harmful early Done, takeover, pre-emption, verification trips, steps, messages.
  These explain success; they are not separate claims.
- **Crashes** count as failures and are reported per cell.
- Losses are reported with wins. With about 40-50 analysable episodes the intervals will be wide (about ±10-15
  points): this pilot decides whether a confirmatory run is worth doing, nothing more.
