# RAILUDL145 — U20 and SDL load basis
Baseline PHYSICALCUT144-QA; no change to section strength, imported CSI actions, geometry checks, or force factors.
## Use
Analysis → Slab Reinforcement → CSI load basis / Ballast:
- Select Equivalent train UDL in CSI.
- Set actual C/L-to-C/L loaded strip width (3.30 m for the 25 m example), applied CSI UDL=30 kN/m².
- Enable Record U20 railway load derivation in Word report. Review entered loaded length, sleeper dimensions and factors.
- Enable SDL derivation and zone schedule. Check actual net ballast cross-section, rail/sleeper weights, side areas/widths. Centre SDL not recorded until confirmed.
- Preview U20 UDL without running CSI or importing results. Then run CSI with the actual loads, reimport all native shell export sets and Calculate Top slab to bind metadata to the new package.
- Main calculation report Chapter 10 contains the load basis before deck results; same section in integrated Deck Word review. Old projects retain old recorded values and are not automatically assigned 30. Recalculate Top slab to refresh evidence.
## Code basis
EN 1991-2:2003 6.3.6.1–6.3.6.3 Figs. 6.4–6.6; 6.3.2 Fig. 6.1 model arrangement; 6.4.5 dynamic effects; U20 and factors are project assumptions. Full-span static equivalence is a total-force case only, not a local envelope.
EN 1991-1-1:2002 Annex A Table A.6 normal ballast 20 kN/m³, UIC60 pair 1.2 kN/m, timber sleepers + fastenings 1.9 kN/m at 600 mm.
## Example, unverified quantities labelled
25 m × 3.30 m per track; 4 × 200 + 64 × (25 − 6.4) = 1990.4 kN; dynamic 1.24 gives 2468.096 kN; 29.9163 kN/m²; recorded 30; ULS example 45.
Ballast trial rectangular area 0.99 m²/track; track SDL 6.9394 kN/m². Outer side area 0.75 m²/side from current project combined 1.50 m²; assumed 1.35 m side width; SDL 13.3333 kN/m². Centre strip 1.70 m: NOT RECORDED. Confirm actual ballast net volume including crib/shoulder, side geometry, rail type, centre installations and OCS loads; slab self-weight stays in DEAD.
## QA
- Python compile checks on changed source passed.
- Isolated calculator, invalid input tests, width/pressure, SDL and streamed Word checks passed; 2-page Word example rendered and visually inspected.
- Full app regression / browser test NOT RUN: execution environment lacks Streamlit, Shapely, Plotly and pytest; package installation blocked by network timeout. Added focused pytest file for the deployment environment. Release is a QA candidate, not a verified installation or design approval.
## Repo summary
Document U20 static strip and SDL basis in deck reports
