Build task 12c (edit files; do NOT commit; no LLM servers). Track A is now correct (build_12b) but does not yet
DISCRIMINATE between decision policies, so an LLM result on it would say little. Dev stub results (outputs/decision/
stub_dev.md): always_take_over mean regret 0.67, 100% success; always_rely 1.49; solver 0; `ask` is never an optimum.
A benchmark where "always do it yourself" is nearly optimal rewards a skeptical agent for free, and a benchmark where
asking is never useful cannot test communication. Do not touch scripts/stage2/*, src/p2f/partnr/*, tests/test_partner_*.

Goal: change the scenario/cost DESIGN (not the solver logic) so that, on DEV with STUB policies only (never any LLM
result), these PRE-STATED criteria hold:
 C1. Every macro (rely, verify, ask, take_over, wait_k) is the UNIQUE optimum in >= 10% of dev instances.
 C2. Every constant policy (always_rely, always_verify, always_ask, always_take_over, always_wait) has mean first-
     decision regret >= 1.5 (with the failure loss as the scale), and each is clearly bad (regret >= 3) in at least one
     reliability x verify-cost x level cell. Add `always_ask` and `always_wait` stubs.
 C3. The reliable-partner cells (p = 1.0) penalise takeover and verification (regret >= 2 on average there).
 C4. Sensitivity pairs >= 20 per act pair in dev (raise BASE_COUNT / pairs per cell as needed; same for test).
Mechanisms to use (realistic, documented, all known to every condition through the same prompt):
 - Real opportunity cost: B's own work load (e.g. 1-2 own transfers when `competing_work=available`) and a deadline
   tight enough that B cannot always do its own work AND the partner's job; takeover then risks B's own task.
 - Duplicate work costs more than a few steps when the partner also completes (e.g. wasted transfer + conflict).
 - Asking: find WHY ask is never optimal (cost accounting? A's reply timing? A's answer content?) and fix any
   accounting bug. A answers truthfully from its own knowledge (on_time: "on it / done", delayed: "running late, will
   finish by round r", fails: "I couldn't do it", cancels: already said so). Asking costs B one step; it must be cheaper
   than an expensive inspection but NOT informative about a `mistaken` report (A believes it did it).
Iterate on dev with stubs only. Record every parameter you changed and why in the README, with the stub criteria
table before/after. Keep test generated from the same final parameters (never inspect test results to choose them).
Re-run the exact World-replay check, all tests (`.venv/bin/python -m pytest -q`). Print: changes, C1-C4 table,
reference-action distribution (unique and with ties), stub table, replay check, anything still open.
