# RAILSDL146 — Central ballast SDL and zone illustration
Baseline: RAILUDL145-QA-CANDIDATE. No changes to imported CSI forces or member strength design.
- Central SDL defaults to ballast depth 0.45 m times the ballast unit weight (20 kN/m³). Depth is independent of under-sleeper ballast. Existing saved manual/unknown central SDL stays manual until the user changes the method.
- Preview U20 UDL + SDL and Recorded SDL / train-load schedule use a shared editable-parameter diagram, schedule and trace. Main Word Chapter 10 and supplemental deck report use the same figure and trace.
- Example 25 m; widths 1.35/3.30/1.70/3.30/1.35 m: outer SDL 13.33, track SDL 6.94, central SDL 9.00 kN/m². Central A=0.765 m², line weight=15.30 kN/m. U20 unchanged. Side concrete density 24 is the recorded project input; check actual reinforced concrete density.
- Select Ballast depth × unit weight method in CSI load basis / Ballast, enter 0.45 m and preview; assign actual SDL to CSI, rerun and reimport shell results, Calculate Top slab. No automatic CSI load application or force scaling.
- Track ballast rectangle remains preliminary; verify net crib/shoulder geometry and avoid duplicated volume. Actual barrier loads, OCS, additional installations and local axle effects require separate checks.
- QA: isolated numeric/migration/validation checks, captured UI rendering helper, Word streaming and two-page visual review PASS. Full Streamlit runtime unavailable (missing Streamlit, Shapely, Plotly, pytest); release candidate, not installation-certified.
