# IGIRDER.ENDCAPACITY132 — QA candidate

Baseline: concrete-section-pro_UAT131-RELEASE130-QA.zip
SHA-256: 3041872efbad787e18ea11a46d0a85bfca67fb2b00376409d2d6e082197f4f37

## Scope
User confirmed model x=0 and x=25 m are physical precast cut ends, not bearing-centre coordinates. Existing project geometry already stores 0 and 25 m, with no extensions. Do not shift the CSI axis, change raw forces, infer anchorage, extend reinforcement, or substitute an interior resistance at a cut. Original private project is not bundled. No new strength/equilibrium/end-region solver or formula. No project schema, solver result version or dependency change.

- Analysis → ULS Strength → Final Composite Flexure: independent left/right physical cut review across all original load cases, exact source-row coverage, numerical/unavailable/missing/ambiguous counts, NO EQUILIBRIUM and exceedance counts. Interior section status and available D/C remain separate. Current whole-member FAIL cannot be downgraded by choosing separate cut-end review. Finite sectional cut capacity alone does not close end-region acceptance; the workspace overall decision with the independent cut review cannot be PASS without such acceptance.
- Demand/capacity and utilization charts label CUT · FAIL / CUT · BLOCKED / CUT · REVIEW at physical x=0/L outside numeric axes. Both Max/Min and selected-case I-girder report figures use stored data. No fabricated numeric point, no inferred capacity, no line spanning missing resistance. Existing gaps remain visible. Only 0/L physical cut axes qualify (extensions/custom noncoincident ends excluded). Compact Mux traces are included in coverage caption.
- No auto-adoption of existing deck/shear layout proposals or development flags. A cut-end label is not an end-region design check. Global raw check caches, statuses and loads remain unchanged.

## How to run (Windows)
Unzip into a fresh folder. Run START_ENDCAPACITY132_LOCAL.bat with the existing approved isolated Python 3.12 environment; it checks dependencies, does not install them, and launches http://127.0.0.1:8514. Open the original JSON and explicitly Calculate Flexure. Compare whole-member and separate cut-end scope; both must retain original FAIL where the solver reports a failure.
- Upper endpoint labels identify cut status; the red capacity path still ends at its last finite stored station if no equilibrium at x=25 m.
- Existing 'Full-span reinforcement / development review' reveals old 20 m deck and stirrup coordinates; adopt only per actual drawings. Do not confirm anchor strength merely to close a plot gap.
- Inspect 'Why φMn is missing' and 'End moments — CSI source / design reference'. Independent end-region load transfer / anchorage is still required; this version does not certify it.

## QA limitations
9 scoped read-only tests passed: original source 464 rows / 8 per cut for exterior girder, artificial stored-result cases (not design results), exact coordinate and duplicate guards, diagram-only exclusion, finite capacity/ratio handling, all-cases FAIL preservation and figure trace invariance. Plotly 5.20.0 available through system package path; production expected 5.24.1. Isolated harness bypasses eager package initializers only; not native integration. Python 3.12.16. Native Streamlit/Word/solver replay blocked by missing dependencies and mismatched Starlette. Previous 109/110 QA evidence for the same private JSON SHA-256 remains historical, not a new calculation. No stable release or deployment approval.
