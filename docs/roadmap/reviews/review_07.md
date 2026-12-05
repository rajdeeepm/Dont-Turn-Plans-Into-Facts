**Fixed?** Yes, both review-06 cases pass on `2fb0f44`. Losing and restoring the room on the same table no longer counts as a move. An unrelated hallway sighting leaves the kitchen search “Already true.” All 62 tracker tests passed. Across the full suite, 120 passed and four checker tests could not create temporary files in the read-only sandbox.

**Blocking** — Each reproduced on full-9 and full-10.

- **Stale baseline.** The robot sees `cup_1` on a hallway shelf, then its map says `unknown`. Out of view, the cup is picked and placed on the kitchen table before the promise. The first post-promise sighting on that table prints “Already done” using the old shelf row.
- **“All” stays done.** Promise to move all cups to the kitchen table. See `cup_1` go from shelf to held to table. Then discover `cup_2` already on the table. “Already done” persists even though `_mask_unmoved` now fails the all-cups check.
- **Wrong destination or object.** Promise a `dining-room table`, then see the cup go from held to a kitchen table. The matcher drops `dining-room` and prints “Already done.” Promise to move “the cup” while `cup_1` is visible on a shelf, then discover `cup_2` already at the destination. The open plan disappears from pending.
- **Search and other actions.** Promise to find `cup_1` in the kitchen. `Explore[kitchen_1]` succeeds with the cup still `unknown`, and the plan disappears from pending. A cup already known in the kitchen can also be picked and placed on another kitchen surface and trigger “Already done” for a search. For `kind=other`, “I’ll tell you when the cup reaches the kitchen” becomes “Already done” on placement while the message is still owed.

**Known limits.** Full-10 can backdate “Already true” when the room becomes known for the same furniture or when a remembered row is stale. Pick-and-place evidence establishes the transition. Actor attribution remains unresolved.

**Verdict.** No. Keep `full_t` and `full_t_o` paused on `2fb0f44`.
hook: Stop
hook: Stop Completed
