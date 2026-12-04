# REPORT.CHARTPARITY100 — Portal Frame native chart routing

Status: QA CANDIDATE; not stable. Baseline is REPORT.OPTIMIZATION99-QA,
SHA-256 e41ca4b312941c9a483ead6fc0cf46bea036203ff6c16fccc4486330c95cefe2.

## Changes
- Portal Frame ULS figures use the Analysis all-active-case chart route; Flexure gets the original prepared imported demand, Shear gets physical joint guards and column-face / ACI h/2 check rows, Torsion and Combined V+T get validated preparation support footprints. The same Analysis static layout is used; no extra report-only span annotation or legend mutation on native routes.
- Transfer and Final Service stress use their respective validated preparation geometry and the Analysis builder parameters. Final Service uses the actual 0.60f'c reference and Class U/C classification traces, not Transfer limits. Stage-specific deflection uses canonical preparation column geometry.
- Native figures require matching stored-result fingerprints; unavailable or empty graphs are not replaced. Print uses the pre-existing native-figure hash verification and scale 2 rendering. No engineering kernel, input schema, dependencies, or result persistence changed.
- Existing system schematic and section previews remain report-specific routes; not verified as native Analysis figures. I-girder, other workflows and actual prestress-loss charts are not completed by this release.

## Verification evidence
- `qa/evidence/report_chartparity100/`: real production-kernel Portal Frame CIP fixture, 8 stored calculation packages, 10 planned native check graphs, 13 planned figures in total, ten chapters. Hypothetical loads and imported displacements; not user project or approved design. Transfer deflection remains REVIEW; overall report REVIEW. No actual Word produced from this fixture in this environment.
- Adapter tests use mocks for the Analysis UI figure functions only, real stored solver results and current fingerprints. Added segmental two-case joint/support retention and no-solve test. Scope: dispatch, not verified native figure rendering or screenshot parity. See regression log and preflight JSON.
- Streamlit, Kaleido, PyArrow, OSQP missing; Starlette and Plotly versions differ from requirements. Installation attempted but no matching Streamlit distribution available from the package source. Native UI export is BLOCKED, not passed. No new illustrative Word document is offered as evidence of the actual app.

## Native runtime QA (next acceptance gate)
For a local machine with the existing project's exact runtime (Python 3.12 recommended; install the existing requirements in an isolated virtual environment if not already available), extract this ZIP in a new folder. Run `RUN_REPORT100_QA.bat` using that Python environment, or run `python -m qa.report_chartparity100_native --out QA_REPORT100_OUTPUT` from the source root. This script does not install packages, deploy the app, or use a user's design model. It generates a fresh hypothetical CIP fixture using actual kernels, opens actual app.py Report/QA via Streamlit AppTest, attempts the real Create Word report button and original Kaleido export; verifies native check figure hashes against pre-export builder hashes, the stored signature, downloaded bytes, and source evidence. It records BLOCKED/FAIL with diagnostics or PASS for report-button integration. This script has passed compile and the expected blocked preflight only here; native execution is not verified. It does not exercise every Analysis UI button and is not independent screen-pixel comparison; Word visual inspection is still required.

Alternatively, for a Streamlit Cloud app, use a separate QA deployment, load an existing Portal Frame project, run actual Analysis checks, create the Word report and optional source evidence from Report/QA, retain the corresponding Analysis screenshots, and review all pages. Do not replace an accepted production deployment merely to test.

Release gate: NO-GO for stable. Complete actual export, Analysis-to-Word graph comparison and visual QA before advancing release; verify all other workflows separately. No deployment performed.
