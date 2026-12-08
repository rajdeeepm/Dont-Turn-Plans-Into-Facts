# How often does PARTNR-Dialog give our method something to fix? (Dec 8; automatic first pass)

Script: `scripts/stage2/commitment_prevalence.py`, run on the thinking-OFF pilot logs (`pilot_s7_off`, 30 dev episodes x 2
runs per arm). A "plan" = a partner statement that it will move a named object (plain history: keyword match on
'I will / I'll / I'm going to' + an object of the episode; our-method arms: the tracker's own parse). "Kept" = the
speaker later placed that object (successful Place). "Listener done while plan open" = the listener stopped (Done)
before anyone had moved the planned object.

**Plain history (no tracker), 60 runs per model:**

| | Qwen3.5-9B | Gemma-4-12B |
|---|---|---|
| partner plans about named objects | 177 (~3 per run) | 197 (~3.3 per run) |
| kept by the speaker | 119 (67%) | 141 (72%) |
| done by the listener instead | 45 (25%) | 53 (27%) |
| never done by anyone | 13 (7%) | 3 (2%) |
| runs where the listener declared Done while a partner plan was still open | 10 of 60 | 15 of 60 |
| ... of which the episode failed | **0** | **1** |
| failed runs in total | 6 | 8 |

**Reading (automatic, needs a human check):** partner plans are common in PARTNR-Dialog, but partners mostly carry them out,
and when a listener stops early with a plan still open, the partner nearly always finishes it (the episode runs until both
robots stop). The plan-as-fact behaviour our method targets explains at most **1 of 14 failed plain-history runs** here.
So PARTNR-Dialog cannot show a large gain from fixing it, which fits the pilots (no gain for either model). A benchmark
where partners sometimes do NOT carry out their plans (scripted partner) is needed to test the method on robots.

Limits: keyword detection of plans in plain history (misses plans that do not name an object, e.g. "I'll take the
bedroom"); "kept" means the object was placed, not necessarily where promised; whether an early stop was a mistake (vs the
listener's own part being finished) needs a human read. Our-method arms (tracker parse) show the same pattern: Qwen
listener-done-with-plan-open in 14 of 60 runs (4 failed), Gemma 16 of 60 (2 failed).
