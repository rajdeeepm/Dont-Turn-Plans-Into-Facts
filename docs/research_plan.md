> **Out of date.** Contains claims later found wrong. See `docs/handoff/02_RESULTS.md`.

# Research plan: from course project to ACL 2027 (with ICML/NeurIPS requirements covered)

## Thesis
LLM agents that coordinate through language mis-update their world model from a partner's
messages — treating plans as completed facts and keeping beliefs that a correction or their own
observation has refuted — and this is a **coordination/architecture problem, not a capability
gap**: it persists in current models, appears with the most natural phrasings under realistic
coordination load, and is removed by making the speech act of each message explicit in the
agent's belief state.

## What Stage 1 already shows (controlled symbolic simulator, frozen method, held-out test split)
- Typed layer: 0.0% unwarranted and 0.0% stale belief updates on both models and both loads;
  every prompting/memory baseline makes them (Qwen raw history 3.5–4.7% unsupported, up to 9.5%
  stale for tagged memory).
- Plan-as-fact is construction-specific: under load, "I'll put the cup in the cabinet." is treated
  as done 25–34% of the time; explicitly marked plans ("My plan is to …") ~0%.
- Ablation without act types fails like the baselines → speech-act typing is the active ingredient.
- Trade-off: the layer is over-cautious about unverified reports (lower probe accuracy on Gemma);
  in rollouts this caution reduces premature "done" (dev: Qwen 28% → 11%).

## Gaps a reviewer will raise, and the experiment that closes each
| # | Gap | Experiment | Venue weight | Suggested owner |
|---|---|---|---|---|
| E1 | Templated messages | **Natural paraphrases**: LLM-generated (several model families) + human-written messages per act; a construction taxonomy (`will`/`'ll`, `going to`, progressive, modal `should`, explicit plan markers, hedges); construction × load analysis tied to the linguistics of future reference and commissives | ACL core | Haebin |
| E2 | Scripted partner | **LLM partner agents** with private goals, real failures and free-form dialogue in our simulator; measure error rates "in the wild" and the layer's effect | ACL + ICML | Rajdeep |
| E3 | Symbolic world only | **EnactToM** (300 Habitat tasks, private observations, constrained communication): integrate the layer into its agent; report pass@k / pass^k | all | Nick |
| E4 | "Thinking / bigger models fix it" | **Thinking on vs off** (3 seeds), frontier API models, and a **scale sweep** within one family (Qwen3.5 0.8B → 27B): does the error persist with scale and reasoning? | all (central to the thesis) | Rajdeep |
| E5 | Is it a human-like or a machine error? | **Human recipients** on a subset (same items, same load): human error rates; plus the blind double annotation (κ) | ACL | Wonje |
| E6 | Does it matter in real dialogue? | **Prevalence in human–human task dialogue** (e.g. TEACh): label commitments/reports and how often they precede non-completion or retraction | ACL | Haebin |
| E7 | Why does it happen? | **Mechanistic**: linear probes for act type and warranted belief across layers; does the model encode intention vs. report but fail to use it under load? attention/patching on message tokens | ICML/NeurIPS core | Nick |
| E8 | Inference-time scaffold only | **Training**: distill the typed-belief behavior into the model (SFT, optionally RL on rollout success); compare to LLawCo-style law fine-tuning; test OOD on E1/E3 | ICML/NeurIPS core | Haebin + Wonje |
| E9 | Cost | Tokens, latency and calls of the layer vs. thinking mode and prompting | all | Rajdeep |
| E10 | Statistics | Mixed-effects logistic regression (random effects for scenario and wording), paired bootstrap, multiple seeds; pre-registered test-split hypotheses | all | Wonje |

## Model panel (E4: generality, not cherry-picking) — open-weight models only (decided Nov 18; fully reproducible)
Every model runs a fixed stratified **panel subset** (all acts, low + high load, terse-wording set;
conditions raw history, speech-act prompt, EVU, ours, ours − act types; 3 seeds when sampling/thinking).
The full grid stays on the two main models (Qwen3.5-9B, Gemma-4-12B).

| Dimension | Models (HF ids checked Nov 18; "gated" = needs the user's HF approval) |
|---|---|
| Families | Qwen, Gemma, Mistral, Llama (gated), Granite, OLMo, Phi, DeepSeek-R1-distill, gpt-oss |
| Generations | Qwen2.5-7B → Qwen3-8B → Qwen3.5-9B → Qwen3.6-27B; Mistral-7B-v0.3 → Ministral-8B → Mistral-Small-3.2-24B; Gemma-3-12B (gated) → Gemma-4-12B |
| Size sweep | Qwen3.5 0.8B / 2B / 4B / 9B / 27B; Gemma-4 E4B / 12B / 31B; Llama-3.1-8B / 3.3-70B (gated) |
| MoE | Qwen3.6-35B-A3B, Gemma-4-26B-A4B |
| Quantization | Qwen3-8B BF16 / FP8 / AWQ-int4; Gemma-4-12B BF16 / QAT-int4 |
| Reasoning | DeepSeek-R1-Distill-Qwen-7B, gpt-oss-20b, Qwen3.5 & Gemma-4 thinking on |

Headline analysis: error rate vs. model size / generation / reasoning, per condition. The thesis
predicts baselines' plan-as-fact and stale errors do not vanish with scale or reasoning, while the
typed layer's stay near zero.

## Paper shapes
- **ACL 2027 (primary)**: phenomenon + benchmark + method. Core = Stage 1 + E1 + E4 + E5/E6 + E3.
- **ICML/NeurIPS (kept viable)**: mechanism + learning. Core = E4 + E7 + E8, with Stage 1/E3 as testbeds.
Both share E4 (thinking/scale), so it runs first.

## Timeline (verify official 2027 dates)
- **Nov 18 – Dec 4**: finish Stage 1 test grid + thinking arm (E4 partial), EnactToM setup (E3), annotation (E5 κ).
- **Dec 7 / Dec 16**: course presentation / report.
- **Dec – Jan**: E1, E2, E3, E4 (scale sweep, API models), E7 pilot.
- **Late Jan**: ICML 2027 deadline (if E7/E8 are ready).  **Feb**: ACL 2027 via ARR.
- **May**: NeurIPS 2027 (E7 + E8 full).

## Infrastructure notes
- Servers: vLLM on deeplearn23 (GPUs 4–7 approved; 0–3 are a teammate's). Throughput is currently
  CPU-bound per engine step; fixing it is a prerequisite for E4.
- All runs are resumable and cached; method versions are frozen and logged.
