Independent read-only review #9: the PILOT RESULTS. Do not edit files. Context: `docs/roadmap/roadmap.txt`,
`docs/roadmap/pilot_plan.md` (reading of each comparison fixed before results), `docs/handoff/08_ROADMAP_EXECUTION.md`
(Dec 5 entries), your reviews 05-08. Pilots ran on the frozen copy you approved in review 08 (repo_s7/LLawCo_s7, commit
de70cfb, tracker full-11). Evidence, all in `docs/roadmap/pilots/`:
- `pilot_off_tables.md`: Pilot A thinking OFF + Pilot B oracle ladder (raw, full_t, advice_t, evu_t, full_t_o, state_o),
  Qwen3.5-9B and Gemma-4-12B, p2f_dev positions 2-31 (30 episodes, 3 scenes) x 2 runs.
- `pilot_on_tables.md`: Pilot A thinking ON (raw, full_t, advice_t, evu_t) and the on/off interaction (paired by episode).
- `think_on.txt`: thinking gate per arm (your think_check.py). `delivery_*`, `oracle_off_*`: after-the-fact checks.
Our reading (08_ROADMAP_EXECUTION.md): (a) Qwen, thinking off: every added block hurts, including true locations only
(state_o -18.3), so on robots the bottleneck is how the planner acts, not belief accuracy; (b) thinking on removes that
harm for Qwen (interaction +21.7 for full_t), reported as one decoding-configuration change; (c) Gemma: no clear
difference anywhere; Gemma fails the thinking gate (cut-offs 4.5-11.5%), so its thinking-on arms are not scored;
(d) 668 of 680 leak hits are false positives (simulator WARNING line, parser retry text); the other 12 are Qwen EVU's own
visible "Thought: ESTIMATE" text; (e) 26 oracle move flags are the simulator's true graph putting a placed object somewhere
other than the Place target (block rows equal the true rows in every case).
Tasks: (1) Are (a)-(e) supported by the evidence, and stated with the right strength? What alternative explanations must
we rule out or report (e.g. prompt length, loops, replanning cap, scene effects, the 6,000-token thinking budget, the
oracle hint text itself)? (2) Do the checks support using these logs (delivery OK; oracle; thinking gate)? Anything
that invalidates an arm? (3) What exactly may we claim in the paper from these pilots, and what not? (4) The most
informative NEXT experiment(s) for roadmap Stages 4-5 given these results, in order, each with the comparison it tests
and how much compute it needs (we have 4 GPUs). Keep it to what changes decisions. Output: Readings, Checks, Claims,
Next. Be concrete and brief.
