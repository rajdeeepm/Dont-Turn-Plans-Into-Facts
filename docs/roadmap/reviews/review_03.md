# Review 03 (GPT 6.2 Sol, high, Codex CLI, read-only), Dec 4 2026

Prompt: prompt_03.md

**Fixed for both reported cases** | A nonnumeric sender leaves the following valid event intact. `{"acts":null}` produces a logged parser error and an empty parse. |
| Oracle and pilot analysis | **Partly fixed** | The oracle label, frozen 30 IDs, infrastructure counts, per-scene contrasts and paired interaction are in place. With 29 IDs missing in both repeats, the analyzer reported 1/30 success and 58/60 infrastructure failures. The oracle helper raises on a missing graph, but the planner catches it and continues without the state block. |

## Stage 0 exit

**Still open.** Both saved reports cover episodes 369 and 370 in all seven arms, with counters and a documented manual audit on full-6 at 250 tokens. My checker probe returned `DELIVERY OK` with wrong message bodies and duplicate wrong ingests. It checks step/role headers and aggregate ingest counts. [Stage 0 audit](</Users/rajdeep/Documents/Bhutu University of Michigan - Ann Arbor Grad/Fall 2026/CSE 595 - Natural Language Processing/Project/docs/roadmap/stage0_audit.md>)

To close it, rerun the two-episode smoke on **`repo_s2`/`LLawCo_s2` at 1024**. Match each simulator-confirmed message by identity or payload to the receiver’s action history, eligible talk prompt and tracker ingest. Verify actual imports, episode/scene/seed pairing, loaded model revisions and effective configs. Audit the full-7 belief transitions after fixing relative `all` and validating search coverage. Check parser and graph fallback events and their effects, and record the actual step-cap and timeout outcomes.

## Decoding

**Acceptable for development pilots once verified.** Freeze settings across arms within each model and mode. The mocked requests used **1024 tokens OFF**, **6250 total ON** with a 250-token base, and **512 for the speech-act parser**. OFF uses greedy decoding and a server stop. ON uses temperature 0.6, top-p 0.95, client-side stop handling and reasoning stripping. Apply top-k 20 and presence penalty 1.5 only to Qwen ON. `P2F_TOP_K` currently also reaches OFF if exported. Gemma uses no Qwen overrides. The two Qwen settings come from its general-thinking guidance, which uses temperature 1.0. [Qwen model card](https://huggingface.co/Qwen/Qwen3.5-9B#best-practices)

Report Pilot A as a **decoding-configuration interaction**. Give cutoff and unusable-output rates with denominators by model, arm and call type, and show full alongside plain history, advice without labels and EVU.

## Verdict

- **Pilot A OFF: hold** until Stage 0 closes and the 1024-token OFF smoke confirms usable actions across the compared arms.
- **Pilot B: hold** until those shared checks pass, oracle failures propagate, and a simulator-checked move and handoff verify both robots’ oracle prompts and private observations in the ordinary arms. Treat `state_o` as a location-access probe. A near-zero result leaves several explanations open.
- **Pilot A ON: hold** until Stage 0 closes and the **same pilot checkout and settings** pass the format check. Require under 5% cutoffs, zero reasoning parsed as actions, and verified legal-action and stop behavior by model, arm and call type. Pilot B’s outcome is independent of this gate.
