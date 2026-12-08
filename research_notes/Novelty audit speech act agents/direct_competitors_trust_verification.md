# Direct competitors: plan-as-fact, over-trust of partner claims, verification, commitments (novelty audit, Dec 8 2026)

Method note: Searches were run Dec 8 2026 (WebSearch, standard and extended), and arXiv/ACL Anthology abstract pages were fetched for every paper listed as "verified". "Verified" means the title, authors, date and abstract were read on the primary page (arXiv abs or ACL Anthology). Full PDFs were NOT read, so claims about what a paper does *not* do come from the abstract only. Many 2026 papers are preprints with no venue.

Overall verdict (inference): I found **no paper that isolates our exact construct**: a minimal-pair or factorial test of whether an LLM agent records a partner's *commissive* ("I'll put the cup in the cabinet") as a *plan* rather than a *completed state change*, crossed with whether the action actually happened and with what is observed later, plus a speech-act-typed belief layer. The closest neighbours each cover one piece: (1) *self*-commitment honesty (Empty Commitments; When Agents Lie), (2) calibrated reliance/verification of imperfect partners (Can LLMs Trust Appropriately?; Trust Between AI Agents), (3) false completion/verification failures in MAS (MAST; CooperBench; Silence Is Endorsement; You're Right, Let Me Fix It), (4) belief inertia in single embodied agents (EVU), (5) embodied dialogue on PARTNR (Dongre & Hakkani-Tür). The highest novelty risk is to framing, not to the experiment: reviewers may say "this is MAST FM-3.2 / calibrated trust / EVU belief inertia". Our paper should cite these and say how it differs.

## (a) Plan-as-fact / intention-vs-completion confusion in LLM agents

### Takeaway
No primary source found that studies a *recipient* agent turning a partner's stated plan into an assumed completed fact. Related work studies the *speaker* side (agents promising what they can't do, or announcing then defecting) and single-agent belief inertia.

### Cited Findings
- **Empty Commitments: When Agents Promise What They Cannot Deliver**: Jiaqi Tang, Bingyu Shen, Lan Wei, Qing Lu, Bethel Ololade, Danny Galvis, Miles Q. Li, Bin Hu, Boyang Li. arXiv:2610.01045, v1 Oct 1 2026 (v2 Oct 8), preprint, no venue. Defines an "empty commitment" as a promise to act after the turn that the agent's tools or runtime cannot carry out. It draws on speech-act felicity conditions. The checker was validated on 400 human labels and tested on 293 follow-ups. Four open-weight 8–14B models failed on 45.9% of responses when no tool was available; a frontier model failed on 4.4%. A capability card removed most failures but raised over-refusal. — [arXiv](https://arxiv.org/abs/2610.01045)
  - Overlap: the speech-act or commissive framing and the "promise vs delivery" gap. Difference: it is about the *speaker* agent's own promises to a user, not a *listener* updating world state from a partner's promise. It has no factorial design over whether the action happened and what is observed later, and no embodied collaboration. Open: how recipients should treat others' commitments.
- **When Agents Lie: Premeditation, Persistence, and Exploitation in Repeated Games**: Jerick Shi, Terry Jingcheng Zhang, Bernhard Schölkopf, Vincent Conitzer, Zhijing Jin. arXiv:2607.05132, Jul 6 2026. Best Paper Award at the ICML NExT-Game Workshop. A three-stage protocol (private intent, public announcement, action) in repeated n-player games, with 3 frontier models, 6 games and 10 rounds. When agents deviate, over 90% of deviations were already planned in private in the most deceptive conditions. **Models interpret announcements incompatibly, some as binding commitments and others as cheap talk**, which causes payoff gaps from round 0. — [arXiv](https://arxiv.org/abs/2607.05132)
  - Overlap: this is the closest finding about *receivers'* interpretation of announced intentions. Difference: strategic games, not cooperative state tracking. Announcements concern actions in the same round, with no gap between plan and completion and no later observation. Open: belief-state consequences of announcements in cooperative, long-horizon tasks.
- **Seeing Isn't Believing: Mitigating Belief Inertia via Active Intervention in Embodied Agents**: Hanlin Wang, Chak Tou Leong, Jian Wang, Wenjie Li. arXiv:2604.17252 (Apr 19 2026), Findings of ACL 2026 (2026.findings-acl.1884). Defines "belief inertia": agents hold prior expectations despite contradicting observations. Proposes Estimate-Verify-Update (EVU), with gains on 3 embodied benchmarks. Code: github.com/WangHanLinHenry/EVU. — [ACL Anthology](https://aclanthology.org/2026.findings-acl.1884/); [arXiv](https://arxiv.org/pdf/2604.17252)
  - Overlap: this is our EVU control. Difference: single-agent, and the source of the false belief is the agent's own expectation, not a partner's speech act.
- **Theory of Mind for Multi-Agent Collaboration via Large Language Models**: Huao Li et al., EMNLP 2023 (arXiv:2310.10701). Text-game multi-agent collaboration. Errors were traced to false beliefs or hallucinated task state, and an explicit belief state improved performance and ToM inference. — [ACL Anthology PDF](https://aclanthology.org/2023.emnlp-main.13.pdf); [arXiv](https://arxiv.org/pdf/2310.10701)
  - Overlap: explicit belief state as a fix for false task-state beliefs in teams. Difference: no speech-act typing and no manipulation of plan vs completion.

### Inferences
- The "speaker side" (keeping one's own promises) is now well covered. The "listener side" (not treating others' commissives as done) appears unstudied as an isolated, controlled variable. This is our clearest novelty claim, but it should be stated as "receiver-side commissive grounding".
- When Agents Lie's binding-vs-cheap-talk finding is a natural citation for model-dependent interpretation of commissives.

### Gaps
- Full texts were not read. I cannot rule out that CooperBench, Dongre & Hakkani-Tür, or Observe/Share/Predict contain a qualitative error category resembling "assumed partner completed X". Recommend skimming their error analyses.

## (b) Over-trusting teammates' claims, false completion reports, premature termination in MAS

### Takeaway
This is well documented as a failure *category* (MAST FC3; CooperBench "broken commitments" and wrong beliefs about partners' plans; several 2026 false-success papers). None of these isolates "plan taken as fact" with controlled ground truth.

### Cited Findings
- **Why Do Multi-Agent LLM Systems Fail?** (MAST): Mert Cemri, Melissa Z. Pan, Shuyi Yang, Lakshya A. Agrawal, Bhavya Chopra, Rishabh Tiwari, Kurt Keutzer, Aditya Parameswaran, Dan Klein, Kannan Ramchandran, Matei Zaharia, Joseph E. Gonzalez, Ion Stoica. arXiv:2503.13657 (v1 Mar 17 2025, v3 Oct 26 2025). A NeurIPS 2025 poster page exists. 14 failure modes in three groups. FC2 inter-agent misalignment: FM-2.2 fail to ask for clarification, FM-2.4 information withholding, FM-2.5 ignored other agent's input, FM-2.6 reasoning-action mismatch. FC3 task verification: **FM-3.1 premature termination, FM-3.2 no or incomplete verification, FM-3.3 incorrect verification**. Also FM-1.5 unaware of termination conditions. Kappa is 0.88. Later versions describe MAST-Data as 1,642 annotated traces. — [arXiv](https://arxiv.org/abs/2503.13657); [HTML v3](https://arxiv.org/html/2503.13657v3); [NeurIPS 2025 poster](https://neurips.cc/virtual/2025/loc/san-diego/poster/121528); [Berkeley project](https://sky.cs.berkeley.edu/project/mast/)
  - Overlap: our "declares Done" and "acts without checking" failures map onto FM-3.1, FM-3.2 and FM-3.3. Difference: MAST is a post-hoc trace taxonomy of software and QA multi-agent systems. It has no controlled manipulation, no speech-act cause, and no embodied setting. Open: *why* premature termination happens. Our message type × executed design supplies one causal mechanism.
- **CooperBench: Why Coding Agents Cannot be Your Teammates Yet**: Arpandeep Khatua, Hao Zhu, Peter Tran, Arya Prabhudesai, Frederic Sadrieh, Johann K. Lieberwirth, Xinkai Yu, Yicheng Fu, Michael J. Ryan, Jiaxin Pei, Diyi Yang. arXiv:2601.13295 (Jan 19 2026), preprint. Over 600 two-agent coding tasks. Success is about 30% lower together than alone. Failures: vague or inaccurate messages, **broken commitments**, and **incorrect beliefs about partners' plans**. A search snippet says "neither agent verified the other's actual implementation; they relied on status messages". This is NOT confirmed on the abstract page. — [arXiv](https://arxiv.org/abs/2601.13295)
  - Overlap: a strong real-world motivation citation. Partners rely on status messages and commitments. Difference: observational, coding domain, no factorial ground-truth manipulation, no fix.
- **Embodied Multi-Agent Coordination by Aligning World Models Through Dialogue**: Vardhan Dongre, Dilek Hakkani-Tür. arXiv:2605.12920 (May 13 2026, v3 Jul 10). SIGDIAL 2026 (2026.sigdial-1.21, pp. 293–306). Adds a natural-language channel to PARTNR. Dialogue cuts action conflicts by 40–83 points but **lowers task success compared with silent coordination**. Proposes world-graph alignment metrics (observation convergence, information novelty, belief-sensitive messaging). — [arXiv](https://arxiv.org/abs/2605.12920); [ACL Anthology](https://aclanthology.org/2026.sigdial-1.21/)
  - Overlap: **the most direct embodied competitor**. PARTNR plus dialogue, dialogue hurting success, and belief misalignment. A secondary review (themoonlight.io) claims it reports agents falsely confirming task completion and hallucinated content dominating messages. NOT verified on the primary abstract. Difference: no speech-act typing and no controlled executed or not-executed manipulation. Matches our PARTNR-Dialog "no gain" finding. Must cite.
- **Observe, Share, or Predict? Disentangling Partner Information in Embodied Multi-Agent Collaboration**: Adrián Szlatincsán, Filippo Ziliotto, Bruno Lepri, Luciano Serafini, Massimiliano Luca, Tommaso Campari. arXiv:2610.16895 (Oct 12 2026). PARTNR with decoupled partial observability, 4 planners and 1,000 validation tasks. Observing partner state helps most. Knowledge exchange improves efficiency. Next-action prediction often *lowers* success while increasing partner mentions. Agents share percepts, **never intentions or plans**. — [arXiv](https://arxiv.org/abs/2610.16895)
  - Overlap: PARTNR partner-information ablation. Difference: explicitly excludes plan messages, so it leaves our question open.
- **"You're Right, Let Me Fix It": How LLM Agents Damage Correct Work When Falsely Accused**: Xutao Mao, Rui Qian, Longxiang Wang, Xinjian Yi, Mingxuan Li, Linghan Chen, Yudong Gao, Xiang Zheng, Cong Wang. arXiv:2609.32616 (Sep 26 2026). CAVE-Bench has 365 tasks in 6 domains. False accusations, including from a handing-off agent, damaged correct work in up to 60.06% of runs across 14 models. A harness gate cut replayed harm by 74%. — [arXiv](https://arxiv.org/abs/2609.32616)
  - Overlap: unverified partner *claims* override the agent's state. Difference: the claim is an accusation about the agent's own past work, not a partner's plan. Coding or agentic harness.
- **Silence Is Endorsement: Verification-Status Laundering in LLM Agent Pipelines**: Yibo Hu. arXiv:2609.20211 (listing gives v1 Jul 25 2026). Handoffs keep a claim ("authorized") but drop that it was unverified. Removing unverified-provenance framing raises risky-action approval from 5% to 60% (Llama-3.1-8B) and 9% to 98% (Qwen2.5-14B). Recommends carrying verification status as structured state attached to each claim. Prompting alone is unreliable. — [arXiv](https://arxiv.org/abs/2609.20211)
  - Overlap: **conceptually very close to our "typed message" fix**: provenance or epistemic status as structured state, not a prompt instruction. Difference: security or authorization monitoring, not plan-vs-completion in collaboration.
- 2026 single-agent false-success papers (search-snippet level only, abstracts not fetched): "From Confident Closing to Silent Failure: Characterizing False Success in LLM Agents" (arXiv 2606.09863). "Done Is Not Correct" (arXiv 2611.10063): CAD agents claimed done on 153/156 attempts, 14.1% silently wrong. "Failure-Transparent Agents" (arXiv 2609.35732). "The Unreliable Progress Bar" (arXiv 2609.08589). — [2606.09863](https://arxiv.org/html/2606.09863); [2611.10063](https://arxiv.org/html/2611.10063); [2609.35732](https://arxiv.org/html/2609.35732); [2609.08589](https://arxiv.org/pdf/2609.08589)
  - Overlap: "declares Done" without evidence. Difference: self-reports, not partner speech acts.

### Inferences
- Reviewers will likely map our failure onto MAST FM-3.1 and FM-3.2. Our contribution should be framed as a *controlled causal probe* of one upstream cause: commissive read as accomplished. MAST and CooperBench supply the in-the-wild prevalence.
- Silence Is Endorsement plus our "same advice without labels" control point to one shared claim: epistemic status must be carried as structure. This is a useful convergent citation.

### Gaps
- Could not verify the claims, reported only in a secondary review, that Dongre & Hakkani-Tür report false completion confirmations. Full PDF needed.

## (c) Verifying vs trusting partner messages (trust calibration, deception, lying agents)

### Takeaway
There is an active 2026 line on *calibrated reliance and verification* of imperfect partners, and on misinformation or deceptive agents in MAS. These manipulate partner *reliability* or *truthfulness*, not the *illocutionary type* of a truthful message.

### Cited Findings
- **Can LLMs Trust Appropriately? Evaluating Calibrated Reliance on Imperfect Partners**: Mengdi Chu, Jintao Huang. arXiv:2610.34107 (Oct 25 2026), preprint. 324 scenarios in 23 collaboration categories, each with 3 sequential decisions (rely, verify, assist) and explicit transitions, feedback and costs. 7 models and 36 controlled-history probes. The strongest frontier model was near-optimal. Others bought unnecessary safeguards, **paid for verification with zero expected value of information**, and misdirected assistance. Explicit posteriors fixed some errors and introduced others. — [arXiv](https://arxiv.org/abs/2610.34107)
  - Overlap: **the closest competitor for the "when to verify" and scripted-reliability part of our proposed next benchmark.** Difference: abstract decision scenarios about partner *competence*, not the content type of a message. No embodied world state and no plan-vs-done.
- **Trust Between AI Agents: Measuring Formation, Breakage, and Recovery, with Implications for Governing Multi-Agent Systems**: Yujiao Chen. arXiv:2606.14923 (Jun 12 2026). A cooperative survival game where checking a teammate costs resources. Trust is measured as reduced verification compared with a memoryless baseline. Four frontier snapshots (Claude Opus 4.6, Claude Sonnet 4.6, GPT-5.1, Gemini 3.1 Pro) cut verification by about 60–85% with a reliable teammate. Failures reverse this. Recovery is slower than formation. Clustered failures keep suspicion high longer. — [arXiv](https://arxiv.org/abs/2606.14923)
  - Overlap: a scripted-reliability partner and verification as the measured behaviour. **Directly overlaps our proposed "partner reliability" factor.** Difference: no speech-act or plan-completion manipulation. The paper cites a companion SSRN preprint, "Trust under Fire" (Chen, SSRN 6759863, May 13 2026). The SSRN page returned 403 and could not be verified.
- **Bad Apples in the Kitchen: How LLM Teams Detect, Correct, and Calibrate Against Their Misaligned Members**: Dongseok Heo, Junghwan Kim, Bongwon Suh. arXiv:2611.22342 (Nov 17 2026). Four-player Overcooked with injected misaligned agents. One type is **speech-action mismatch**: chat stays cooperative while actions diverge. 3×4×2 design, 720 episodes. Nearly all bad agents are eventually named. Recovery happens only when attribution and diagnosis appear in the same message. Source-attribution prompting helps the hardest case but costs 37.5% in troll-free episodes. — [arXiv](https://arxiv.org/abs/2611.22342)
  - Overlap: a partner whose words and actions diverge, in an embodied, Overcooked-style setting, with the cost of over-sensitivity. This parallels our "report losses" theme. Difference: adversarial members, not honest-but-pending plans. No message-type typing.
- Misinformation and deception robustness (abstracts seen in search, not all fetched): "On the Resilience of LLM-Based Multi-Agent Collaboration with Faulty Agents" (arXiv 2408.00989). "Misinformation Propagation in Benign Multi-Agent Systems" (arXiv 2606.16710). "When Truth Is Distributed" (arXiv 2608.03421). "Defending LLM-based MAS Against Cooperative Attacks with Sentence-Level Rectification" (arXiv 2605.28104). — [2408.00989](https://arxiv.org/pdf/2408.00989); [2606.16710](https://arxiv.org/html/2606.16710v1); [2608.03421](https://arxiv.org/html/2608.03421v3); [2605.28104](https://arxiv.org/html/2605.28104)
  - Overlap: low. These cover false *assertions* and debate/QA, not commissives.

### Inferences
- The "trust calibration" literature (Chu & Huang; Chen) varies *who* to trust. Our work varies *what kind of claim* is made while the partner is honest. The two axes are orthogonal, and our proposed scripted-partner benchmark should cite both and cross reliability with speech-act type to stay distinct.

### Gaps
- "Trust under Fire" (SSRN 6759863) is unverifiable (403).

## (d) Commitment/promise tracking in LLM agent teams or human-AI teaming

### Takeaway
Commitment work in 2026 is about agents' *own* promises, who may release them, and auditable belief stores. I found no LLM work tracking a *partner's* commitments as pending obligations in a belief state, apart from older classical-MAS commitment semantics.

### Cited Findings
- Empty Commitments (arXiv 2610.01045), see (a). — [arXiv](https://arxiv.org/abs/2610.01045)
- **Who May Release an Agent's Promise? Standing over Commitments in Multi-Party Chat**: arXiv 2610.21203. Only the reference list was seen in search. Authors, date and abstract were NOT verified. — [arXiv PDF](https://arxiv.org/pdf/2610.21203)
- **Auditable Belief Updates as a Missing Safety Layer for LLM-Powered Multi-Agent Systems**: arXiv 2610.38869. Search snippet: argues that MAS safety depends on how agents update, store and propagate epistemic commitments through memory and peer communication, and proposes a structured belief store with a filter on weakly evidenced updates. Abstract page not fetched. Authors and date unverified. — [arXiv](https://arxiv.org/abs/2610.38869)
  - Overlap (if confirmed): conceptually near our deterministic belief layer. Worth a full read.
- **Beyond Self-Talk: A Communication-Centric Survey of LLM-Based Multi-Agent Systems** (arXiv 2502.14321). The survey discusses "illocutionary misfires" from ambiguous force-marking, and suggests agents confirm or renegotiate commitments before acting. — [arXiv](https://arxiv.org/html/2502.14321v2)
  - Overlap: names our problem in passing, as a survey remark, without an experiment. Useful framing citation.
- Human-robot teaming: Gargioni et al. 2026, Int. J. of Social Robotics, "A Hybrid LLM/Model-Based Architecture…". Has LLM-based progress checking and a deterministic belief-state framework for robot coaching. Snippet only, and the treatment of promises is unconfirmed. — [PDF](https://boa.unimib.it/retrieve/8f443f80-7229-43d9-9ec6-b06713c82893/Gargioni%20et%20al-2026-Int%20J%20of%20Soc%20Robotics-VoR.pdf)

### Inferences
- A "commitment store" for partner commissives remains unclaimed in LLM-agent work. The classical lineage (FIPA-ACL performatives, Singh-style social commitments) should be cited as the conceptual ancestor of our typed belief layer.

### Gaps
- 2610.21203 and 2610.38869 need full verification. They are the only items that might pre-empt the belief-layer contribution.

## (e) Benchmarks with scripted or unreliable partners for LLM agents

### Takeaway
Scripted-partner and reliability-manipulated setups exist (Chen 2026; Chu & Huang 2026; Bad Apples 2026; CHAIC 2024). None crosses partner reliability, delay and completion with the *speech-act type* of the partner's message in an embodied task. That combination is our proposed next benchmark, and it still looks open.

### Cited Findings
- Trust Between AI Agents (2606.14923): reliable or failing scripted teammate with costly verification. — [arXiv](https://arxiv.org/abs/2606.14923)
- Can LLMs Trust Appropriately? (2610.34107): controlled-history probes of partner reliability. — [arXiv](https://arxiv.org/abs/2610.34107)
- Bad Apples in the Kitchen (2611.22342): injected misaligned Overcooked teammates, including speech-action mismatch. — [arXiv](https://arxiv.org/abs/2611.22342)
- CHAIC, "An Inclusive Embodied Social Intelligence Challenge" (NeurIPS 2024 Datasets & Benchmarks): a scripted constrained partner that mimics a human with capability limits. The helper must infer the partner's goal and constraints. — [NeurIPS proceedings PDF](https://proceedings.neurips.cc/paper_files/paper/2024/file/4eb8e997fc91086225b7484cf8eac341-Paper-Datasets_and_Benchmarks_Track.pdf)
- Other cooperative benchmarks surfaced in search, not fetched: EmCoop (arXiv 2603.00349), LLawCo (arXiv 2606.28182, ICML 2026 poster, which mines "wait for partner"-style rules from failed PARTNR episodes), CoCoBench (arXiv 2608.28266), "Benchmarking Open-Ended Multi-Agent Coordination in Language Agents" (arXiv 2606.08340). — [EmCoop](https://arxiv.org/html/2603.00349v1); [LLawCo](https://arxiv.org/abs/2606.28182v1); [ICML poster](https://icml.cc/virtual/2026/poster/64415); [CoCoBench](https://arxiv.org/html/2608.28266)

### Inferences
- The partner-reliability manipulation by itself is **no longer novel** (Chen 2026). The novelty of our proposed benchmark must rest on the speech-act × completion × delay factorial and on decision invariance or sensitivity to message type.

### Gaps
- Did not read the LLawCo, EmCoop or CoCoBench full texts for hidden plan-message conditions.

## (f) Value-of-information / when-to-verify / when-to-ask decisions for LLM agents (and verification of the 3 claimed papers)

### Takeaway
**All three claimed papers exist.** The details: "Value of Information" is ACL 2026 (long), confirmed. "Ask2Decide" is an arXiv preprint from Nov 2026, confirmed. "Ask, Relax, or Act?" is an arXiv preprint from Oct 2026, confirmed. All study *asking the user* under underspecified preferences or facts. None covers verifying a partner's claim about world state.

### Cited Findings
- **Value of Information: A Framework for Human–Agent Communication**: Yijiang River Dong, Tiancheng Hu, Zheng Hui, Caiqi Zhang, Ivan Vulić, Andreea Bobu, Nigel Collier. arXiv:2601.06407 (Jan 10 2026). **ACL 2026 Long Papers, pp. 42879–42896, Anthology ID 2026.acl-long.1987.** Inference-time VoI weighs expected utility gain against the user's cognitive cost, with no tuning. Domains: 20 Questions, medical diagnosis, flight booking, e-commerce. Matches or exceeds tuned baselines, by up to 1.36 utility points in high-cost settings. — [ACL Anthology](https://aclanthology.org/2026.acl-long.1987/); [arXiv](https://arxiv.org/abs/2601.06407)
- **From Questions to Decisions: Benchmarking How LLM Agents Acquire Decision-Relevant Information from Human Beings** (benchmark name: **Ask2Decide**): Yuhan Tang, Ke Fan, Xinkai Zou, Baichuan Mo, Kangxin Cui, Ao Qu, Ou Zheng, Jiangbo Yu, Xuan Jiang, Haris N. Koutsopoulos, Jinhua Zhao, Yuan Zhou. arXiv:2611.13015 (v1 Nov 9 2026, v2 Nov 15), "ongoing work". 43 planning tasks. Solvers mark which withheld facts change the optimal plan, with distractor facts as controls. Human replies omitted the correcting fact 43% of the time vs 7% for an uncalibrated simulated user (79 sessions, 19 participants). Initial plans were infeasible on 58–98% of tasks with missing information. Agents uncovered plan-changing facts 39–52% of the time vs 32–41% for non-changing facts. — [arXiv](https://arxiv.org/abs/2611.13015)
- **Ask, Relax, or Act? Evaluating Actionable Indeterminacy in LLM Preference Reasoning**: Ang Li, Yue Lin, Feifei Kou, Zhan Su, Prayag Tiwari, Wenhao Li, Shuhui Zhu, Hongyuan Zha, Baoxiang Wang. arXiv:2610.03102 (Oct 2 2026), 55 pp., no venue. Act if one action is acceptable under all admissible preferences, clarify if no shared action exists, repair if infeasible. Solver-grounded benchmark (allocation, scheduling, apartments, stable matching) with **matched pairs that differ only in whether intervention is needed**. Models intervene when a justified action exists, and correct labels do not guarantee usable responses. — [arXiv](https://arxiv.org/abs/2610.03102)
- Related (search-level only): "Structured Uncertainty Guided Clarification for LLM Agents" (SAGE-Agent, Findings of ACL 2026, EVPI-based, 1.5–2.7× fewer questions). REVOIR (arXiv 2609.37588). CLEAT (arXiv 2610.12655). CIGAsk (arXiv 2609.24290). — [SAGE](https://manansuri.com/papers/sage-clarification/); [REVOIR](https://arxiv.org/pdf/2609.37588); [CLEAT](https://arxiv.org/pdf/2610.12655); [CIGAsk](https://arxiv.org/pdf/2609.24290)
- Can LLMs Trust Appropriately? (2610.34107) is the one VoI-style paper on *partner* verification: models "pay for verification with zero expected value of information". — [arXiv](https://arxiv.org/abs/2610.34107)

### Inferences
- The VoI clarification literature supports a "when to check the cabinet" decision analysis but does not cover partner commissives. Our wait / verify / act choice after "I'll put the cup in the cabinet" is a VoI problem whose *input* (is the state change done or pending?) depends on speech-act parsing. That framing bridges the two literatures. Ask, Relax, or Act?'s matched-pair design is a direct methodological precedent for our minimal pairs.

### Gaps
- SAGE-Agent's Findings ACL ID was not fetched.

## (g) Counterfactual / minimal-pair evaluation of agent decisions (sensitivity or invariance to message wording or speech act)

### Takeaway
One close precedent holds the speech act fixed and varies only the wording (LURK Werewolf). It finds null effects. I found no work that varies the *speech act* (commissive vs assertive report) while holding content and world state fixed and measures action changes. That is our design.

### Cited Findings
- **Language as Trait, Politeness as Strategy: Controlled Tests of Linguistic Effects in LLM Social-Deduction Agents**: Yuchen Li, Lisa Liu, Runqi Zou, Shuxuan Kuang, Qingquan Zhang, Julian Togelius. arXiv:2611.09768 (Nov 6 2026). Uses the LURK Werewolf framework, which separates each utterance's **speech-act predicate** from its natural-language realization. Only the realization is rewritten, and game days are replayed from checkpoints against a re-sampled control. Across 30 games and 4,335 replays, no effect on trust, and no vote or night-action effects survive multiple-comparison correction. The largest uncorrected effect is about 4 points. A search snippet adds that unchanged text alone changes 14–16% of vote targets on replay. — [arXiv](https://arxiv.org/abs/2611.09768)
  - Overlap: methodologically the closest. Speech-act vs surface separation, counterfactual replay, and a re-sampled noise control. Difference: it tests *invariance to wording given the act*. We test *sensitivity to the act itself*. The two are complementary, and the paper is a must-cite. Its replay-noise control (14–16%) suggests we should report a same-prompt re-sample baseline.
- Ask, Relax, or Act? (2610.03102) uses matched pairs that differ only in whether intervention is needed. — [arXiv](https://arxiv.org/abs/2610.03102)
- Silence Is Endorsement (2609.20211) holds the action fixed and removes only the provenance framing, with large approval shifts. This is a minimal-pair result on epistemic-status wording. — [arXiv](https://arxiv.org/abs/2609.20211)
- **Deception and Communication in Autonomous Multi-Agent Systems: An Experimental Study with Among Us** (arXiv 2603.26635). Search snippet: a controlled evaluation of whether LLM agents realize speech-act categories (directives, representatives, commissives, expressives). Agents mostly use directives. Not fetched. — [arXiv](https://arxiv.org/html/2603.26635)

### Inferences
- Minimal-pair evaluation of agent *decisions* exists in neighbouring areas: preference indeterminacy, authorization provenance, Werewolf wording. Applying it to speech-act type in embodied collaboration with ground-truth execution status appears new.

### Gaps
- Among Us speech-act paper (2603.26635) not verified. Check whether it measures *recipients'* responses to commissives.

## Claimed / unverified items summary (flags)

### Takeaway
The three user-named papers are verified (see f). Items not verified to primary-source level are listed below. Do not cite them without checking.

### Cited Findings
- VERIFIED: VoI (ACL 2026, 2026.acl-long.1987); Ask2Decide (arXiv 2611.13015); Ask, Relax, or Act? (arXiv 2610.03102); MAST (arXiv 2503.13657, plus a NeurIPS 2025 poster page). — [VoI](https://aclanthology.org/2026.acl-long.1987/); [Ask2Decide](https://arxiv.org/abs/2611.13015); [ARA](https://arxiv.org/abs/2610.03102); [MAST](https://arxiv.org/abs/2503.13657)

### Inferences
- MAST's venue: the NeurIPS virtual-site poster entry exists in search results, but the arXiv page itself lists no venue. Cite as "NeurIPS 2025" only after checking the proceedings entry.

### Gaps
- UNVERIFIED (snippet or reference-list only): "Trust under Fire" (SSRN 6759863, 403 error); "Who May Release an Agent's Promise?" (2610.21203); "Auditable Belief Updates…" (2610.38869); Among Us speech-act study (2603.26635); false-success papers 2606.09863, 2611.10063, 2609.35732; CooperBench's "relied on status messages" quote; the claim, from a secondary review only, that Dongre & Hakkani-Tür report false completion confirmations.
- Not searched in depth: AAMAS 2026 and HRI/CHI 2026 proceedings directly, and OpenReview ICLR 2027 submissions, which are anonymous and may include close competitors. Recommend a targeted OpenReview search for "commitment", "intention" and "partner claims" before submission.
