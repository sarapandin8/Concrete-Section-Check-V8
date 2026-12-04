# REPORT.IGIRDERPARITY101 — scoped QA candidate

Baseline: `concrete-section-pro_REPORT-CHARTPARITY100-QA.zip`, SHA-256 `26d33259eb61435a6a9cd78242da9476cb4bf9e21d9fdd630455ec1973e2cf17`.

## Scope
- The I-girder Word ULS route formerly exported a single controlling source occurrence even for a qualified native CSI Max/Min family. For each member/check, plan the accepted paired native figures for the controlling LC family. Flexure, shear and torsion use demand/capacity; combined V+T uses utilization. The other LCs and every occurrence remain in stored tables and evidence. This is deliberately not an all-LC figure atlas.
- Revalidate governing case, family token and exact occurrence membership when creating a figure. Use `igird_maxmin_charts.make_bound_figures` directly, and verify returned figure member/check/bound/source identity. Preserve canonical Figure JSON through the Word preparation stage. No other family's bound is borrowed. Missing bound and demand-only/absent utilization are explicitly noted. Static or unqualified source data retain the previous single-case report route.
- Both bounds are constructed by the accepted shared builder for each rendered figure; no solver runs in that builder. Runtime and memory impact of the added figures have not yet been measured on the pinned stack.
- Changes to existing production code are limited to report routing and release identifiers. No solver, input hash, project schema, dependencies or UI analysis code changed. Native browser-specific layout is not separately verified.

## Evidence
`qa/evidence/report_igirdparity101/regression.txt`: 41 passed, 0 failed in scoped tests (`test_report_igirdparity101.py`, `test_report_chartparity100.py`, `test_report_native99.py`, `test_report_final98.py`). The new tests use actual archived CSI Excel source vectors but hypothetical stored result rows and a mocked paired-builder return for routing; they are not a real I-girder design or UI rendering test. Existing tests cover real production-kernel hypothetical CIP/SLS/PMM results and adapter tests. No complete app suite or native Kaleido export was run.

`qa/evidence/report_igirdparity101/QA_Report101_Result.json`: runtime preflight BLOCKED. Streamlit, Kaleido, PyArrow, OSQP absent; installed Plotly and Starlette do not match pins. Do not declare a stable release or fabricate a Word example.

## Next gate (on a machine with the existing pinned runtime)
- `RUN_REPORT100_QA.bat`: Portal Frame CIP report-button integration gate retained from 100.
- `RUN_REPORT101_QA.bat`: new I-girder ULS report-button integration gate. No dependency installation or deployment. It calculates two hypothetical girders with production ULS kernels; independently selects the governing family and calls the native paired builder, expects 16 ULS paired figures, then runs the app Report/QA button and checks figure digests, embedded image count, download bytes and evidence archive. It is syntax checked and preflight tested only; successful end-to-end execution is NOT established. It does not click through Analysis UI, and does not provide complete SLS/deflection results for I-girder.
- If the runtime is ready, run the appropriate command from the extracted source root. Return the output directory (JSON status, actual DOCX and evidence ZIP when generated). Review actual Word pages and compare with Analysis; missing data remain incomplete. User's actual engineering project must be checked separately. Do not deploy over the last working version for testing alone.
