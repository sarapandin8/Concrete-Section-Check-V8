# REPORTMEM149 — Cloud report export memory recovery
Baseline: RAILOPTION148.
- At <384 MiB of cgroup headroom, release only the idle renderer owned by the active report session, run GC and best-effort Linux allocator trim, recheck. The existing 96 MiB hard guard stays in place.
- Dense deck slab plan, profile, punching and track figures are isolated from previous renderer batches. No other report or analysis session is killed.
- All existing charts and report sections retained. No trace reduction, resolution change, or engineering calculation change.
- Release the final renderer before Word packaging. Diagnostic stage now records the attempted stage and post-failure memory.
- Test: 70 simulated protocol replies using real owned subprocesses, 70 embedded Word fixture pictures, hard guard recovery/no recovery, ample/unknown headroom. 4 tests passed; real Kaleido and Streamlit cloud RAM profile not available. Do not treat this as verified under the actual 3 GiB Cloud project.
- If even a fresh export fails with no idle renderer to release, inspect the updated diagnostic stage and cgroup headroom; sufficient host RAM still required.
Repo summary: Reclaim report renderer memory under pressure and isolate dense slab charts without reducing report content.
