# IGIRDER.ULSCOVERAGE108 — QA candidate

Baseline: full IGIRDER.AUTOSYNC107 archive (SHA-256 3200a1b9852d0189424d228e5f73055f2f2aeba46e54acd27e117cf0a938f4a0).

## Objective
The supplied 25 m screenshot is a Final Composite Flexure Max demand/capacity plot, U1A, BOBJ1 / Left Exterior Girder. At x=25 m it shows unavailable phiMn and the selected control is FAIL (D/C infinity). This is not evidence that the source force table is incomplete. The actual 25 m ULS project/results were not supplied; a sectional equilibrium failure is a possible cause, not a confirmed diagnosis for that project.

## Changes
- Use exact calculated/source station coordinates instead of three-decimal display labels in longitudinal capacity plots and station-region hover. Keep the legacy formatted-station fallback where no exact coordinate is stored.
- Developed flexure and compact CSI shear plot paths insert unavailable (NaN) placeholders for absent source case/station rows, without modifying original results. I-girder/native CSI torsion does not extend nearest capacity to missing ends; use stored calculated diagram rows or expose unavailable values. Legacy non-I-girder torsion rendering remains unchanged.
- Native Max/Min and selected-case report figures attach a read-only audit of original source rows: numeric, unavailable, missing, ambiguous or qualified torsion screen. The audit is not a pass/fail certification and does not count supplemental diagram rows as original checks. Detailed reasons are visible in Max/Min workspace. Exact stored source case/station and optional Excel-row identity are retained.
- Shared figure footer discloses the coverage count in Analysis/Report. No engineering solver equations, input forces, JSON schema, dependency pins or production cache persistence changed.
- Existing legitimate capacity gaps, FAIL/REVIEW, and independent end/anchorage checks remain. Do not extrapolate missing phiMn, zero-fill, or automatically move support/cut-end coordinates.

## Verification and blockers
- Final scoped regression: 102 passed, 4 deselected, 8 warnings (see qa/evidence/igird_ulscoverage108/pytest_final.txt). Includes actual 25 m SLS workbook parser regression and a hypothetical 25 m axial-flexural equilibrium test at a cut end, not the user's 25 m ULS model.
- Initial broader run was interrupted; separate test run exposed PyArrow import errors (pytest_targeted.txt). Three report-state tests and a supplied-model test were excluded from the final scoped run; updated Max/Min and report footer assertions require the complete integration run.
- Streamlit, Kaleido, PyArrow, OSQP absent; native browser UI and full Word export not tested. No stable release approval, no deployment.
- Combined V+T ratio/source coverage is audited; a full end-to-end graph verification across every workflow has not been completed. Audit does not establish that an allowable capacity exists at an invalid or unanchored physical cut.

## Next real-model check
Open the current 25 m Project JSON with its original ULS forces. Recalculate Final Composite Flexure and inspect U1A Max/Min x=25 m under `Why φMn is missing — source / development / equilibrium` and source coverage audit. Verify actual support and physical end positions, axial-force sign and reference, developed strand/ordinary bar anchorage, and stored equilibrium trace. Do not change geometry just to remove a missing line.
