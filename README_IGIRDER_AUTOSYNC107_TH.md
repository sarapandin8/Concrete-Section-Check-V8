# IGIRDER.AUTOSYNC107 — QA candidate
Baseline: IGIRDER.STATIONGUARD106. See CURRENT_RELEASE.json.

## Span synchronization
- If the previous full-span endpoints are demonstrably 0/L, resizing the span synchronizes physical ends to the new span, with end solid/taper lengths retained. Legacy Custom 0/L moves to Follow Loads Span; actual offsets and inconsistent/unknown legacy coordinates are preserved for review.
- Recheck end detailing/references after span changes. Imported ULS/SLS station and force records are not stretched, shifted, clamped or deleted. Reimport load data matching the new geometry where required.
- Clear obsolete span/end editor widget state on project load. No new JSON schema or engineering equation.

## SLS graph coverage
- In native SLS stress plots with unique Excel row identities, align each fiber to the exact source row and station, preserving coincident Before/After cuts. Missing or ambiguous stress results remain NaN and are not connected across gaps. No values are generated for absent source stations.
- Display expected/finite fiber point counts, distinct coordinates, selected-case scope and coverage warnings below the chart; include CSI source metadata in audit. Shared builder also used by Word.
- Actual private 25 m source workbook: 2 girders, 3 case/step series per girder, 58 rows each, 30 distinct coordinates, 348 total. Scoped stress calculation uses hypothetical section/strand inputs; both concrete components and both fibers checked against stored rows. Actual current screenshot/Cloud result not independently reproduced; ULS capacity gaps remain a separate audit.

## QA
- Prior scoped span-sync regression before graph additions: 135 passed, 5 skipped, 1 deselected, 8 warnings. Collection of Streamlit-dependent test_igird_slsimport23.py was blocked; see evidence.
- Final targeted run after graph additions: 92 passed, 8 warnings (includes real supplied legacy JSON and real supplied workbook, both excluded from deploy archive). These runs overlap and must not be summed. Tests exercise real numerical kernels plus simulated widgets/adapters; native Streamlit UI, Kaleido Word export and Cloud deployment not verified. No stable approval.
- SLS105 staged allocation remains REVIEW under assumed simple-span pre-composite history; no change to SLS stress limits or prestress losses.
