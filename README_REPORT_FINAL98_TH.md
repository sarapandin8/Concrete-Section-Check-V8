# REPORT.FINAL98 — QA Candidate, not Stable Release

Baseline: complete REPORT.VERIFICATION97-QA. No solver, dependencies, schema or persistence changes. No deployment.

- Preserve every stored governing row, without re-ranking/compacting the decision summary. Compact Word uses a single primary summary where possible, with full supporting fields cross-referenced by Report row in Appendix B. When appendices are disabled, keep long source rows and span tables instead of suppressing them.
- Bind Word to source signature and version through core document identifier. Register each embedded figure number/title and SHA-256. Reject mismatched source signature, figure order/identity, or image bytes when packaging evidence. Evidence provenance records the exact Word SHA-256. This is an integrity check, not a digital signature or engineering acceptance.
- Synchronize report version, print profile, runtime label and release manifest. Runtime diagnostics explicitly identify missing packages rather than raising PackageNotFoundError.

QA: 132 existing scoped regression tests passed, 1 skipped, 2 warnings; 7 new tests passed. No failures in these runs. Six pages of the hypothetical Word example were visually reviewed, with two charts rendered using independent Chromium/Plotly and the production report layout. SLS section solver ran on hypothetical inputs; shear rows are synthetic. Evidence images are byte-identical to the embedded images. This does not constitute end-to-end native app export. Wide SLS tables still use several panels; overall production page-count reduction is not established. Native Streamlit, Kaleido and PyArrow are unavailable here; full-app tests for all workflows remain open. Before stable release, run the existing native UI export verification plus all representative project reports, including Portal Frame, I-Girder and Deck Slab; verify stored controls, figures and Word pages. Do not replace the accepted production version until the gate passes.

Repository summary: Preserve every governing decision row, bind Word evidence to source and figure identities, and synchronize report release diagnostics.
