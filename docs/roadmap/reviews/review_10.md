**Bugs**

- `scripts/stage2/s0_oracle_check.py:152` flags valid `_o_n`, `_o_m`, and `_o_m_n` logs as ordinary-arm leaks and exits 1. Fixing suffix detection alone still leaves line 65 rejecting correctly masked rows.
- `scripts/stage2/run_partnr_dialog.py:167` accepts `_m` on non-state arms. The unplanned `full_o_m` arm sets the mask flag but still prints `table_3 in kitchen_1, TRUE location (oracle)` because masking only runs in state mode.

All 129 tests passed, four with an in-memory temp fixture. The checked-in planner passed the double-patch and prompt checks for all ten planned arms. The lab copy was unavailable locally.
