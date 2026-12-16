Review task (READ-ONLY; do not edit files). Quick BUG review of Track B just built from
`docs/roadmap/reviews/build_13.md` (runbook `docs/roadmap/pilots/track_b.md`): `src/p2f/partnr/partner.py`, the new
`s0j`/`s0k` patches in `scripts/stage2/patch_llawco.py`, the changes to `scripts/stage2/run_partnr_dialog.py`,
`pilot.sh`, `analyze_pilot.py`, `commitment_prevalence.py`, and the new `partner_check.py`, `partner_metrics.py`,
`partner_competence.py`, `partner_weak.sh`, tests `tests/test_partner_*`. Reference LLawCo source (patched s9, before
s0j/s0k): `vendor_ref/LLawCo_s9/habitat_llm/`. Only report things that would make a robot run wrong, crash, or
mis-measured (file:line, concrete scenario, consequence). Skip style.
Check: (1) with P2F_SCRIPTED_PARTNER UNSET and no per-agent model vars, is every patched code path byte-for-byte the
old behaviour (old arms must stay comparable)? (2) the scripted robot never calls the LLM, never emits Done, and the
episode-end change cannot end an episode early or hang forever; (3) the commitment message goes through the same Talk
path as LLM messages and is rendered to the receiver exactly like an LLM message (no extra markers the receiver sees);
(4) outcome sampling deterministic per (episode, seed) and identical across arms; (5) per-agent model routing reaches
planner AND talk calls of the right robot only; (6) partner_check/partner_metrics regexes match the log lines the
patches actually print; (7) anything in run_partnr_dialog/manifest changes that would break resuming old run folders.
End with: GO for a dev smoke test / must-fix list.
