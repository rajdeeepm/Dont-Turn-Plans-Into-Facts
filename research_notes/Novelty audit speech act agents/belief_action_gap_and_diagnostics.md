# Novelty audit: belief-action gaps, oracle-state diagnosis, embodied communication failures

Scope: verify papers the user listed (some claims came from a pasted analysis), and search for other 2025-2026 work that threatens the novelty of "Don't Turn Plans Into Facts" and the proposed direction (decision-grounded epistemic reasoning over speech acts; counterfactual speech-act interventions; decision sensitivity / invariance; decision regret; "correct information can hurt bounded LLM policies").
Search date: 2026-12-08. All facts below were read from primary pages (arXiv abstract/HTML, ACL Anthology, NeurIPS virtual page, project pages) unless marked "snippet only".

Verification summary (all 7 named papers EXIST; details differ from the pasted claims in several places):

| Claimed paper | Exists? | Claim accuracy |
|---|---|---|
| Okcu et al., Belief-Action Gap | Yes, arXiv 2610.17444, 12 Oct 2026 | Accurate (200 traj., 3,194 steps, report + activation probes, IRL, reasoning-text and activation interventions). Single model: gpt-oss-20b. |
| Chu & Shen, What Must LLM Agents Communicate? | Yes, arXiv 2611.33318, 24 Nov 2026 | Accurate (sufficiency / selection / utilization; information theory; distributed prediction). |
| Jia et al., Oracle-State Intervention | Yes, REALM 2026 (ACL Anthology 2026.realm-1.6) | Accurate in gist; numbers: 420 failed WebArena trajectories, <10% recovered by late repair, continuous oracle state +19-38%. |
| Dongre & Hakkani-Tur, Aligning World Models Through Dialogue | Yes, arXiv 2605.12920 + SIGDIAL 2026 (2026.sigdial-1.21) | Conflict reduction is 40-83 pp in the arXiv abstract but 41-93 pp in v3 body text; success drop 5-37 pp (SC condition) confirmed. Models are Claude 3.5 Sonnet/Haiku + Mistral Large, not open models. |
| EnactToM (Juneja et al.) | Yes, arXiv 2605.09826 | Accurate (300 tasks; 0.0% Pass^3 hard split vs 45.0% literal probes). Simulator not named on abstract/project page. |
| CRAFT | Yes, arXiv 2603.25268 (v1 26 Mar 2026, v2 28 Apr 2026) | Accurate on decomposition; "oracle evaluations" = oracle-legal-move support for the Builder and oracle adherence analysis, not a full-information oracle ablation. |
| Context, Reasoning, and Hierarchy (CAIS 2026) | Yes, arXiv 2605.16205; ACM CAIS '26, DOI 10.1145/3786335.3813149 | Partly accurate: added deliberation tools hurt in all model families; added raw observations / history on top of a compact state hurt for several (not all) models. The headline is that a deterministic state-tracking layer HELPS (up to +76%). |

---

## Q1. "The Belief-Action Gap in Language Model Agents" (Okcu et al.)

### Takeaway
Verified. A tightly controlled single-model (gpt-oss-20b) grid-world study showing task-relevant state/value information is represented more reliably than it is used in action; defines a belief-action gap as expected-value loss of the chosen action vs the best action under the decoded belief. It is the closest conceptual threat to a "decision regret under belief" framing, but it has no partner, no speech acts, no embodied simulator, and no "added correct information hurts" experiment.

### Cited Findings
- Title "The belief-action gap in language model agents"; authors Ayse Sila Okcu, Weisheng Wang, Tongmeng Xie, Niall Dalton, Angelos Nalmpantis, Raghu Arghal, Mario Giulianelli; arXiv:2610.17444 (cs.LG), v1 submitted 12 Oct 2026; 25 pages, 10 figures — [arXiv abs](https://arxiv.org/abs/2610.17444)
- Beliefs estimated with report-based and representation-based (activation) probes; action values estimated with inverse RL; abstract: "task-relevant state and value information is often represented more reliably than it is reflected in behaviour"; some failures come from how information is translated into action, not from missing information — [arXiv abs](https://arxiv.org/abs/2610.17444)
- Setup: 200 trajectories / 3,194 decision steps (plus separate 95 trajectories / 1,276 decisions for reasoning-time analysis); only gpt-oss-20b, temperature 0.7; fully observable text-rendered 9x9 DoorKey grid, 142 valid task states, deterministic transitions — [arXiv HTML](https://arxiv.org/html/2610.17444v1)
- Gap definition: R = max_a' E_{s~q}[g(T(s,a'))] - E_{s~q}[g(T(s,a_t))], decomposing expected regret Delta = R + I (I = expected value of perfect state information) — [arXiv HTML](https://arxiv.org/html/2610.17444v1)
- R falls from 0.467 to 0.268 across reasoning (held-out 0.316 to 0.199) while belief entropy rises; held-out Delta only 0.700 to 0.670 — [arXiv HTML](https://arxiv.org/html/2610.17444v1)
- Interventions: transplanting whole reasoning chains moves the action (transplanted action prob 0.598-0.673 vs 0.129-0.165 for own action, 396 pairs); single-sentence injection flips the action in 100% of early cuts (c<0.7), 62.5% late (c>=0.95), neutral sentence only 9.6%; rank-1 activation steering 3.6% = random-direction baseline; 12-token window replacement 20.8% — [arXiv HTML](https://arxiv.org/html/2610.17444v1)
- Of 682 action-change events only 14 (2.1%) coincide with a change in report correctness — [arXiv HTML](https://arxiv.org/html/2610.17444v1)
- No experiment adds correct information to the prompt and measures harm (only reasoning-text edits) — [arXiv HTML](https://arxiv.org/html/2610.17444v1) (first 100k of 116k chars read)

### Inferences
- Overlap: the "decision regret under the agent's belief" quantity and the "know but don't act" framing are now claimed. Our paper should cite this and position regret over speech-act-induced beliefs as an application, not a new metric.
- Open: (a) multi-agent / partner communication; (b) speech-act type (plan vs fact) as the intervened variable; (c) added correct external information as a prompt intervention (our oracle-row and "withheld" rows); (d) embodied simulator; (e) thinking on/off contrast; (f) more than one model.
- Its sentence-injection results (a single supportive/contradicting sentence flips actions) are a mechanistic cousin of our finding that an added block changes behavior regardless of content.

### Gaps
- The last ~16k characters of the HTML (likely appendix/limitations) were not read.

---

## Q2. "What Must LLM Agents Communicate? From Information Loss to Communication Failures" (Chu & Shen)

### Takeaway
Verified. Theory-plus-experiment paper on distributed prediction: separates sufficiency, selection, and utilization of communicated information; shows agents can fail to use information even when it was communicated. Overlaps our "utilization failure" story conceptually, but it is non-embodied, prediction-focused, and does not treat speech-act type (commitments vs assertions).

### Cited Findings
- Title as claimed; authors Yi-Yun Chu, Xiaobin Shen; arXiv:2611.33318, v1 24 Nov 2026 — [arXiv abs](https://arxiv.org/abs/2611.33318)
- Studies when a team with distributed evidence makes accurate joint predictions; three requirements: sufficiency, selection, utilization; uses information theory and communication complexity with controlled experiments and message-level analysis — [arXiv abs](https://arxiv.org/abs/2611.33318)
- Findings: "local probability reports can discard essential information" and performance penalties closely match theoretical information loss; query-first interaction helps when relevant evidence depends on a private query, but compact one-shot representations can remove that advantage; agents can fail to select or use information even when it is communicated — [arXiv abs](https://arxiv.org/abs/2611.33318)

### Inferences
- Overlap: the claim "communicated information that is sufficient is still not used" is now published for LLM teams. Our "even oracle-correct locations hurt" result is a stronger variant (information is not only unused but harmful), which this paper does not appear to claim.
- Open: embodied action, sequential decisions, speech acts (plans vs facts), harm from correct information, decoding/thinking effects.

### Gaps
- Only the abstract page was read; full experimental numbers and models not extracted.

---

## Q3. "Causal Decomposition of LLM Agent Failure via Oracle-State Intervention" (Jia et al.)

### Takeaway
Verified (REALM 2026). Closest methodological precedent for our oracle test: they replace a failing agent's history with ground-truth structured state. Their result is the opposite sign of ours: continuous oracle state helps (+19-38%), late repair helps little (<10%). Our result (oracle-true locations HURT Qwen without thinking by 18 pts, and masked rows hurt too) is a counterpoint they do not report.

### Cited Findings
- Authors Leqi Jia, Muhammad Saadat, Marlin Wong, Adithya Venkatesh, Kiran Nijjer; Proceedings of the Second Workshop for REsearch on Agent Language Models (REALM 2026), Budapest, Oct 2026, pp. 68-85; Anthology ID 2026.realm-1.6; [PDF](https://aclanthology.org/2026.realm-1.6.pdf) — [ACL Anthology](https://aclanthology.org/2026.realm-1.6/)
- Oracle-state intervention replaces accumulated history with ground-truth structured state; 420 failed WebArena trajectories; models Qwen3.5-27B and GPT-5.2 — [ACL Anthology](https://aclanthology.org/2026.realm-1.6/)
- Replacing context after failure recovers <10% of failed trajectories; human annotators attribute only 11.7% of failures to context errors; continuously maintained oracle state improves success 19-38%, and its advantage over self-generated state grows from 7% to 18% with trajectory length — [ACL Anthology](https://aclanthology.org/2026.realm-1.6/)

### Inferences
- Overlap: "oracle structured state as a causal diagnostic" is published; we cannot claim the oracle-intervention idea itself. We can claim the (a) masked-oracle / content-free control ("withheld") that separates content from format/length, (b) negative effect, (c) embodied multi-agent setting, (d) thinking-mode interaction.
- Notably they used Qwen3.5-27B; our Qwen3.5-9B harm could be a scale/bounded-capacity effect, which is consistent with framing "correct information can hurt bounded policies".

### Gaps
- Full PDF not read; whether they include a content-free / masked-state control, or a thinking on/off comparison, is unknown.

---

## Q4. "Embodied Multi-Agent Coordination by Aligning World Models Through Dialogue" (Dongre & Hakkani-Tur)

### Takeaway
Verified (arXiv + SIGDIAL 2026). The most direct embodied threat: same substrate (PARTNR + dialogue, two LLM agents), shows dialogue cuts action conflicts but lowers task success, and documents hallucinated/forecasted references (60-69% of mentions) and a case where a claimed-but-false completion was accepted by the partner. The pasted conflict range (-40 to -83 pp) matches the arXiv abstract but the v3 body says 41-93 pp; success -5 to -37 pp is correct for the SC condition. They do not intervene on speech-act type, do not maintain a deterministic belief store, and use closed models.

### Cited Findings
- Authors Vardhan Dongre, Dilek Hakkani-Tur; arXiv:2605.12920 (v1 13 May 2026, v2 16 May, v3 10 Jul 2026), cs.MA — [arXiv abs](https://arxiv.org/abs/2605.12920); published at SIGDIAL 2026 — [ACL Anthology](https://aclanthology.org/2026.sigdial-1.21/); project page — [UIUC](https://uiuc-conversational-ai-lab.github.io/partnr-dial-wmd/)
- Extends PARTNR with a dialogue channel; metrics observation convergence, information novelty, belief-sensitive messaging; abstract: dialogue reduces action conflicts by 40-83 pp but lowers success vs silent coordination — [arXiv abs](https://arxiv.org/abs/2605.12920)
- v3 body: models Claude 3.5 Sonnet, Claude 3.5 Haiku, Mistral Large; 100-episode PARTNR validation subset (Sonnet N=80 paired); conditions Silent, SC (synchronous costed), ACF (async cost-free), each "sparingly"/"encouraged" — [arXiv HTML v3](https://arxiv.org/html/2605.12920v3)
- Sonnet success: Silent 0.706, SC 0.529 (-17.7), SC-enc 0.471 (-23.5), ACF 0.412 (-29.4), ACF-enc 0.392 (-31.4); SC drop across models: Sonnet -17.7, Haiku -36.8, Mistral -5.0; no model where dialogue raised success; body text gives conflict reduction 41-93 pp (inconsistent with abstract's 40-83) — [arXiv HTML v3](https://arxiv.org/html/2605.12920v3)
- Hallucinated or forecasted references are 60-69% of mentions; pooled alignment negative but grounded alignment positive; belief-sensitive messaging negative (-0.085 SC, -0.232 ACF) — [arXiv HTML v3](https://arxiv.org/html/2605.12920v3)
- Failure modes include premature termination after STATUS/CONFIRM exchange, belief desynchronization with near-verbatim BLOCKED cascades, oscillating false confirmations, repeated status re-announcements; Episode 315: an agent claimed a phase complete when it was not, partner confirmed, episode ended with 0 progress — [arXiv HTML v3](https://arxiv.org/html/2605.12920v3)

### Inferences
- Overlap: "dialogue looks like coordination but lowers success" and "forecasted references contaminate world models" are close to our "plans become facts" thesis. "Forecasted references" is essentially plan-as-fact contamination measured at the world-graph level. We must cite this prominently and differentiate.
- The project page slug "partnr-dial" suggests their setup may be the origin or sibling of the PARTNR-Dialog setting we use (inference; not verified — check our data provenance).
- Open: speech-act labels as the intervention; deterministic belief store; oracle / masked-state controls; open-weight models; thinking on/off; loop analysis of action traces (they report message cascades, not action loops).

### Gaps
- Could not parse the SIGDIAL PDF (binary); venue confirmed via ACL Anthology URL and PDF metadata "sigdial 2026". Whether the camera-ready numbers differ from arXiv v3 is unknown.

---

## Q5. EnactToM ("An Evolving Benchmark for Functional Theory of Mind in Embodied Agents")

### Takeaway
Verified. Benchmark showing a large literal-vs-functional ToM gap in embodied multi-agent tasks (0.0% Pass^3 on hard split vs 45.0% on belief probes). It owns the "belief reports vs functional actions" framing in embodied multi-agent settings, but has no speech-act intervention or added-information harm result.

### Cited Findings
- Authors Gurusha Juneja, Dylan Lu, Saaket Agashe, Parth Diwane, Edward Gunn, Jayanth Srinivasa, Gaowen Liu, William Yang Wang, Yali Du, Xin Eric Wang; arXiv:2605.09826 (v1 11 May 2026, v2 15 May 2026); no venue listed — [arXiv abs](https://arxiv.org/abs/2605.09826)
- 300 embodied multi-agent tasks in a 3D household with partial observability, private information, constrained communication; formally verified for solvability and epistemic depth; evolving (regenerated from frontier failures) — [arXiv abs](https://arxiv.org/abs/2605.09826)
- All seven frontier models 0.0% Pass^3 on the hard split vs 45.0% average literal belief-probe accuracy; 93% of sampled failures are epistemic coordination breakdowns (withholding information, ignoring partner constraints, misallocating messages) — [arXiv abs](https://arxiv.org/abs/2605.09826)
- Models: Gemini-Pro, Gemini-Flash, GPT-5.4, O3, Kimi-K2.5, GPT-5.4-mini, DeepSeek-v3.2; standard split best single-run 42.5% (Gemini-Flash), Pass^3 22.5%; failure breakdown of 40 samples: withholding 7/40, misallocating messages 4/40, epistemic chain breakdown 8/40 — [project page](https://enact-tom.github.io/); code — [GitHub](https://github.com/UCSB-AI/EnactTom)

### Inferences
- Overlap: the "knowing beliefs vs acting on them" gap in embodied multi-agent settings is published. Our contribution must be the causal speech-act intervention and the harm-from-correct-information finding, not the existence of a gap.
- EnactToM is a natural second testbed for our method (memory notes it as part of the publication plan).

### Gaps
- Simulator (Habitat or otherwise) not named on the abstract or project page; full PDF not read.

---

## Q6. CRAFT: Grounded Multi-Agent Coordination Under Partial Information

### Takeaway
Verified. Collaborative 3D construction with three partial-view Directors and a Builder; decomposes failures into spatial grounding, mind/belief modeling, and pragmatic sufficiency. Finds stronger reasoning models do not reliably coordinate better and frontier models score higher on grounding/mind-modeling but lower on progress. "Oracle" here is an oracle-legal-move scaffold for the Builder, not a full-state oracle ablation.

### Cited Findings
- Authors Abhijnan Nath, Hannah VanderHoeven, Nikhil Krishnaswamy (Colorado State); arXiv:2603.25268, v1 26 Mar 2026, v2 28 Apr 2026 ("Added revisions, corrected typos and additional analysis"); no venue listed — [arXiv abs](https://arxiv.org/abs/2603.25268)
- Multi-sender Bounded Pragmatic Speaker formulation; 15 models (8 open-weight, 7 frontier incl. reasoning); "stronger reasoning does not reliably" yield better coordination; smaller open-weight models often match or beat frontier systems; better individual communication does not guarantee collaboration — [arXiv abs](https://arxiv.org/abs/2603.25268)
- Builder receives up to 5 oracle-legal moves per turn; remove gap correlates with oracle adherence (r = -0.543); frontier models higher on SG (0.829 vs 0.658) and MM (0.642 vs 0.502) but lower progress (0.387 vs 0.525); Gemini-3-Flash best progress 0.675; Qwen-32B fail rate 0.850; reasoning models given larger token budgets (2,000-3,000 vs 512) as config, not tested effect; no loop failure mode, closest is a "correction spiral" — [arXiv HTML v2](https://arxiv.org/html/2603.25268v2) (first ~100k of 196k chars read)

### Inferences
- Overlap: "reasoning capability does not translate into coordination" and "communicating well is not acting well" are published. Our thinking-on/off interaction is different: we find thinking removes harm from added blocks, which CRAFT does not test.

### Gaps
- Second half of the HTML (appendix with any oracle ablations) not read.

---

## Q7. "Context, Reasoning, and Hierarchy" (CAIS 2026)

### Takeaway
Verified. CybORG cyber-defense POMDP study: a deterministic state-tracking layer with compressed history is the most cost-effective design (up to +76% return); adding deliberation tools hurts for all model families (up to 3.4x lower return); adding raw observations or history on top of a compact state hurts several models but not all. The pasted claim "adding architectural components or redundant history hurts" is partly right; the paper's headline actually supports deterministic state, like our belief store.

### Cited Findings
- Title "Context, Reasoning, and Hierarchy: A Cost-Performance Study of Compound LLM Agent Design in an Adversarial POMDP"; authors Igor Bogdanov, Chung-Horng Lung, Thomas Kunz, Jie Gao, Adrian Taylor, Marzia Zaman; arXiv:2605.16205 (15 May 2026) — [arXiv abs](https://arxiv.org/abs/2605.16205); ACM CAIS '26 — [CAIS program](https://www.caisconf.org/program/2026/papers/context-reasoning-and-hierarchy-a-costperformance-study-of-compound-llm-agent-de/), [DOI](https://doi.org/10.1145/3786335.3813149)
- 3,475 episodes, five model families / six models, twelve configurations; deterministic state-tracking layer improves mean return "by up to 76%" over raw observations; distributed deliberation "degrades performance relative to hierarchy alone" for all five families, up to 3.4x lower return at 1.8-2.7x tokens — [arXiv abs](https://arxiv.org/abs/2605.16205)
- Adding raw observations to the compact state: Llama -102.6 vs -57.1, Qwen -69.0 vs -61.5 ("Adding raw observations to a clean state summary often dilutes the signal"); adding history hurt four models but helped two; +question/+critique/+improve on Qwen worsened -61.5 to about -92; +CoT helped four models but hurt Llama (-57.1 to -100.8); no native thinking-mode test; no loop failure mode (closest: "passivity amplification") — [arXiv HTML](https://arxiv.org/html/2605.16205)

### Inferences
- Overlap: "more context / more components can hurt a bounded LLM policy" is shown, but with redundant or raw information, not with correct, compact, task-relevant information. Our oracle-true-locations harm and masked-row harm are stronger, cleaner claims.
- Supports our design choice (deterministic state) while contrasting our negative finding for Qwen without thinking.

### Gaps
- Second half of HTML not read; exact Qwen model version not extracted.

---

## Q8. FANToM, SimToM, and knowing-doing gap papers

### Takeaway
FANToM and SimToM are verified as older QA-style ToM work (not agents acting). The knowing-doing gap is established (Schmied et al., ICLR 2026), and a NeurIPS 2026 workshop paper (Fan) is an unexpected close threat: it splits failure into estimation error vs belief-conditioned regret and finds a belief-state carry scaffold can HARM, with duplicated history driving harm in a weak model.

### Cited Findings
- FANToM: "A Benchmark for Stress-testing Machine Theory of Mind in Interactions", Kim et al., EMNLP 2023 main (pp. 14397-14413), arXiv:2310.15421; QA over multi-party conversations with information asymmetry; LLMs well below humans even with CoT or fine-tuning — [ACL Anthology](https://aclanthology.org/2023.emnlp-main.890), [arXiv](https://arxiv.org/abs/2310.15421v3)
- SimToM: "Think Twice: Perspective-Taking Improves Large Language Models' Theory-of-Mind Capabilities", Alex Wilf, Sihyun Shawn Lee, Paul Pu Liang, Louis-Philippe Morency, arXiv:2311.10227 (16 Nov 2023); two-stage prompting that first filters context to what a character knows — [arXiv](https://arxiv.org/abs/2311.10227)
- "LLMs are Greedy Agents: Effects of RL Fine-tuning on Decision-Making Abilities", Schmied, Bornschein, Grau-Moya, Wulfmeier, Pascanu; arXiv:2504.16078 (Apr 2025); ICLR 2026; studies greediness, frequency bias, knowing-doing gap (87% correct rationales but failure to act); RL fine-tuning on CoT narrows the gap; bandits and Tic-tac-toe — [arXiv](https://arxiv.org/abs/2504.16078v1), [ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/cf2fcda40de8520027af2eadcafdecd6-Abstract-Conference.html)
- NEW THREAT: "Diagnosing the Stated-Belief-to-Action Gap in LLM Sequential Decision Agents", Vincent Marciano Fan, NeurIPS 2026 workshop "Who Verifies the Agents? Toward Reliable Agent Development" (poster) — [NeurIPS virtual](https://neurips.cc/virtual/2026/172999), [OpenReview](https://openreview.net/forum?id=SwV66LGUSY)
  - Repeated-pricing game with exact EV oracle; splits failure into estimation error and belief-conditioned regret; frontier beliefs largely correct (TV 0.063) but actions insensitive to beliefs (GPT-5.5 same price on 99% of decisions); a no-training belief-state-carry + re-evaluation scaffold widened estimation error vs token-matched control (TV 0.088 vs 0.052); removing duplicated history left the harm on frontier models but removed it on the weak model — [NeurIPS virtual](https://neurips.cc/virtual/2026/172999)
- "Knowing What You Know Is Not Enough: Large Language Model Confidences Don't Align With Their Actions", arXiv:2511.13240 (title seen in search results only) — [arXiv PDF](https://arxiv.org/pdf/2511.13240)

### Inferences
- Fan (2026) is the closest match to our "belief-store scaffold can hurt" and "token-matched control" design, and to "decision regret under stated belief". Cite and differentiate: single-agent pricing game, no speech acts, no embodiment, and the action metric was insensitive in frontier models.
- The knowing-doing gap framing is not novel; our novelty must be causal speech-act interventions and the counterfactual decision-sensitivity / invariance tests in an embodied partner setting.

### Gaps
- SimToM published venue not confirmed in this pass (arXiv page lists none). 2511.13240 content not read.

---

## Q9. Added correct/extra information hurting agents; thinking mode and context robustness; loops vs decoding

### Takeaway
Distractor/noise harm to reasoning models and agents is well documented in 2026 (NoisyBench: up to 80% drop, inverse scaling with test-time compute). I found no paper showing that CORRECT, compact, task-relevant information (oracle state) hurts an embodied agent, nor one showing that a content-free masked block causes the same harm, nor one showing thinking mode removes such harm; the nearest evidence points the other way (more reasoning can worsen distractor robustness). Loops are documented (DeLoop) but attributed to history compression, not decoding; decoding-loop links exist mainly for text-level repetition.

### Cited Findings
- "Lost in the Noise: How Reasoning Models Fail with Contextual Distractors", Seongyun Lee, Yongrae Jo, Minju Seo, Moontae Lee, Minjoon Seo; arXiv:2601.07226 (12 Jan 2026); NoisyBench over 11 datasets incl. tool use; up to 80% drop; agentic workflows over-trust noisy tool outputs; inverse scaling: more test-time compute -> worse in noisy settings; prompting/SFT/context engineering do not reliably fix; proposes RARE reward — [arXiv abs](https://arxiv.org/abs/2601.07226)
- "Reasoning Shift: How Context Silently Shortens LLM Reasoning", arXiv:2604.01161: reasoning traces shorten when irrelevant/extra context is added (search snippet only) — [arXiv HTML](https://arxiv.org/html/2604.01161v2)
- "DeLoop: Repeated Actions as Self-Supervision for Long-Horizon Agents", Tianle Chen et al. (11 authors), arXiv:2610.19376 (14 Oct 2026): agents re-issue earlier tool calls with identical observations; loops native in Qwen, Llama, Gemini agents and much more common under history compression; DPO fix cuts Qwen3-8B loop share 57.3% -> 6.1% on CodeGym; Qwen3-32B success 37.7% -> 44.8%; no decoding analysis — [arXiv abs](https://arxiv.org/abs/2610.19376)
- "When Do Repetition Loops Lock? Truncation Sampling, Bounded Penalties, and a Blind Spot in DRY", arXiv:2610.24715 — bounded penalties and DRY leave some loops running to the generation limit (search snippet only; text-generation level, not agent actions) — [arXiv PDF](https://arxiv.org/pdf/2610.24715)
- "Beyond Perfect APIs", arXiv:2601.00268 — irrelevant information gave the largest average agent drop (~27%) (search snippet only) — [arXiv PDF](https://arxiv.org/pdf/2601.00268)
- "Not All Gap Correction Helps: A Geometric View of External Information in LLM Inference", arXiv:2602.08294 — performance rises then falls as corrective effect grows (search snippet only) — [arXiv PDF](https://arxiv.org/pdf/2602.08294)
- A search snippet attributed to Aegis (arXiv:2508.19504) a claim that stripping the prompt to essentials fixed failures; the abstract does not contain this — [arXiv abs](https://arxiv.org/abs/2508.19504) (UNVERIFIED claim)

### Inferences
- Our "withheld rows hurt as much as true rows" result reframes harm as a format/length/attention effect, not a content effect; this is distinct from the distractor literature (which uses irrelevant content) and from Jia et al. (oracle helps). It is the most defensible novel piece, but it must be framed carefully because thinking-on also changes sampling (top-k 20, presence penalty 1.5, token budget); the literature (DeLoop; repetition-loop papers) means reviewers will ask whether the loop fix comes from decoding rather than reasoning. A thinking-off run with the thinking-mode sampling settings is the needed control.
- "Correct information can hurt bounded LLM policies" is weakly anticipated by Fan (belief carry harms), CAIS (raw obs hurts), NoisyBench (distractors hurt); the specific claim with oracle-true content plus masked control appears open.

### Gaps
- No paper found that directly tests thinking on/off as a moderator of harm from added correct context in agents. No paper found linking agent action loops (not text repetition) causally to presence penalty / top-k settings.
- Several items above are snippet-level only (Reasoning Shift, Beyond Perfect APIs, Not All Gap Correction Helps, repetition-loop DRY paper).

---

## Q10. Overall novelty-threat assessment

### Takeaway
Every named paper exists. Taken together they close off "LLM agents know but don't act", "dialogue makes embodied agents look coordinated but fail", "oracle structured state as a diagnostic", and "belief-conditioned regret" as standalone contributions. What remains open (as far as this search found): causal, counterfactual speech-act interventions (plan vs fact labels) with decision-sensitivity/invariance tests; harm from correct, compact information with a content-free masked control in an embodied multi-agent simulator; and the thinking-mode x added-context interaction, provided the decoding confound is controlled.

### Cited Findings
- Belief-action gap metric and intervention methodology: [Okcu et al. 2026](https://arxiv.org/abs/2610.17444); stated-belief-to-action regret with harmful scaffold: [Fan 2026](https://neurips.cc/virtual/2026/172999)
- Utilization failure of communicated information: [Chu & Shen 2026](https://arxiv.org/abs/2611.33318)
- Oracle-state intervention helps when continuous: [Jia et al. 2026](https://aclanthology.org/2026.realm-1.6/)
- PARTNR + dialogue lowers success; forecasted references 60-69% of mentions: [Dongre & Hakkani-Tur 2026](https://arxiv.org/html/2605.12920v3)
- Literal vs functional ToM gap in embodied tasks: [EnactToM](https://arxiv.org/abs/2605.09826)
- Reasoning does not reliably improve coordination: [CRAFT](https://arxiv.org/abs/2603.25268)
- Deterministic state helps; extra deliberation / raw obs can hurt: [Bogdanov et al. CAIS 2026](https://arxiv.org/abs/2605.16205)
- Distractors hurt reasoning models; more test-time compute worse: [NoisyBench](https://arxiv.org/abs/2601.07226)

### Inferences
- Highest-risk overlaps, in order: Dongre & Hakkani-Tur (same substrate, forecasted-reference contamination ~ plans-as-facts), Fan (belief scaffold harms + regret decomposition), Okcu (belief-action gap metric), Jia (oracle-state method, opposite sign).
- Recommended differentiation: (1) intervene on speech-act type counterfactually (same content as plan vs fact) and measure decision change; (2) keep the masked-oracle control as the key evidence that harm is not about content; (3) disentangle thinking from its sampling settings before claiming "reasoning removes harm"; (4) report Gemma null result alongside.

### Gaps
- This search did not exhaustively cover OpenReview ICLR 2027 submissions (posted fall 2026) or ACL Anthology EMNLP 2026 main proceedings; a dedicated pass there is advised.
