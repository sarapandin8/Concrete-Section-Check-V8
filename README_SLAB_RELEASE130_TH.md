# SLAB.RELEASE130 — scoped release verification

Baseline: SLAB.DETAILOPT129, SHA-256 f0ee26d8b9b0b3d79c2d97fa37126da641b5491495455d625fb5c660d7849f13.

- Word report now uses the same retained construction comparison as Analysis. Compact decision table includes least nominal steel, simple grid, and a numerically eligible supplemental zone if present. Lists the reference minimum before preferences separately. No solver calls in report; no automatic adoption or persisted runtime evidence. Preferences are not code limits.
- Reject negative/nonfinite ULS and Service zone utilization before aggregating maxima. Missing result is not a numerical pass; preserve known failure precedence. Direct Word builder and current-study gate check the source fingerprint and construction preference consistency. Version bump invalidates older runtime studies.
- Scoped tests: 29 targeted (4 new), 47+47 other Deck regression = 123; I-Girder 46 passed with 8 warnings. Real 25 m JSON and SLS workbook supplied as environment variables for the relevant I-Girder tests. Full suite not run. No new engineering formulas, dependencies or project schema.
- Synthetic QA replay: 160 elements, 640 ULS + 640 independent Service records, target 1.00, 24 uniform trials, 10 within numeric target, 11 including supplemental zone; 5 match construction preferences. All remain REVIEW. Word generated from retained solver evidence through Chromium renderer injection, then rendered to 5 pages with LibreOffice and visually inspected. 6 figures. Not native Streamlit/Kaleido or actual project Deck evidence. The standalone replay uses direct report builder, not UI acceptance.
- Native gate executed preflight-only and blocked by unavailable dependencies / mismatched versions. No native UI cases executed; no stable approval. Existing RUN_NATIVE_RELEASE125.bat and SETUP_NATIVE_RELEASE125_ISOLATED.bat are retained as the current gate procedure (manifest identifies 130). Only isolated testing recommended; no production replacement. Real Deck forces, actual detailing, fatigue, punching, interface and biaxial checks remain separate. No global optimization or construction approval.

Reproduce from repo root using `python qa/evidence/slab_visualpro128/nonui_runner.py -q -p no:cacheprovider` with test files recorded below. Non-UI wrapper is not native Streamlit.

Targeted: test_slab_release130, test_slab_report123, test_slab_detailopt129, test_slab_integrated122.
Regression A: test_slab_decision126, test_slab_visualpro128, test_slab_code127, test_slab_advisor118, test_slab_optimize119, test_slab_detail120.
Regression B: test_slab_crack121, test_slab_release124, test_slab_smooth116, test_slab_visual117, test_native_release125.
I-Girder: test_igird_modelsync109, test_igird_ulscoverage108, test_igird_slsimport105_core, test_dirty_state (CSP109_REAL_PROJECT_JSON and CSP105_REAL_SLS_XLSX supplied).
Report replay: `python qa/evidence/slab_release130/replay_report.py /path/to/qa.docx` (requires QA Chromium/Playwright). Native gate: `python -m qa.native_release125 --preflight-only`.
