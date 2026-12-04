# REPORT.PROFESSIONAL96 — source-aware report chart QA candidate

Baseline: complete REPORT.RECOVERY95-QA archive (SHA-256 650a995b62f0be77bcefbb83887e95306019dc1180ee7603380f69fd76e13bb2). Not a deployment or a certified stable release.

## Changes
- Shared workflow report beam/utilization charts and imported I-girder action overview use recorded case/stage/member/Max-Min/row-set/source identity fields rather than merging same-name cases. If x is duplicated within an otherwise identical group or a station is missing, use points rather than assuming a connecting path. Signed imported actions remain signed; generic beam strength charts explicitly plot absolute magnitudes as before. Nonfinite numeric values remain gaps. No zero fill or extrapolation.
- Display stored overall/governing and component utilization curves where available. No additional resistance computation. Printed C1/C2 keys map to full recorded group identity, with a Word caption for ambiguous station paths or missing coordinates. Stress point plots preserve stage and case while retaining point labels.
- Fix inherited PMM report context mutation: copying warnings before appending prevents read-only report inspection from modifying stored solver warnings.
- Both report signature versions and print presentation version advance. No engineering equation, solver, project JSON schema, dependency, user-input, or result-cache change. Native I-girder strength and crossbeam figure-generation routines remain unchanged.

## Verification
120 scoped pytest tests passed (8 new tests plus 112 inherited); no solver/UI-runtime integration claimed. See qa/evidence/report_professional96/pytest.txt. Independent Chromium + locally installed Plotly 6.5.2 rendered three real Plotly images from synthetic rows. The production Word builder embedded these through a patched QA-only renderer; actual image bytes matched Evidence ZIP image bytes. LibreOffice rendered all four pages of the synthetic layout and they were visually reviewed. This is not the pinned Plotly 5.24.1/Kaleido 0.2.1 renderer or a real project report. Coincident source values can overlap visually; exact values remain in source records. The full suite, Streamlit UI, native static image exporter, Portal Frame CIP/segmental and I-girder production model end-to-end exports, real project D/C discrepancy, and total page-count improvement remain unverified. Do not deploy over an accepted production version yet.

## Next release gate
In the pinned deployment environment, run the existing report integration suite and the seven sample production workflow exports, plus deck slab; verify source parity, missing-figure behavior, figure counts, actual governing station/ratio and inspect all Word pages. No solver calls or changes to stored engineering results during reporting.

## Repository summary
Separate source-qualified report curves, retain duplicate stations as points, expose stored utilization components and fix read-only warning mutation.
