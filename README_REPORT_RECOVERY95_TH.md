# REPORT.RECOVERY95 — report export recovery (QA candidate)

Based on the complete user-supplied REBAR.RECOVERY94 source archive. All non-report production files are byte-identical. No solver, code equation, project schema, input or result cache change; no deployment.

- Wide report tables repeat the report ordinal, station, case and member/stage where available. Row ordinals distinguish repeated x positions and Max/Min records, and are not source Excel row numbers. Full original values remain in source/evidence tables.
- Worksheets keep all calculation steps together with chapter/worksheet-specific note IDs. Removed forced worksheet page breaks and note renumbering in appendices. Heading/table pagination guards applied; known input labels are human-readable.
- Native I-girder Word print plots use a vertical dotted line at the stored controlling station; the old curve-only marker is hidden in the print copy, not the source plot. No force ordinate fabricated for detailing D/C. Source plotted values and audit coordinates retained.
- The optional source identity key is emitted after supporting records to include late aliases. Case type retained. Span tables are not omitted if figures are disabled or not mandatory. Empty governing summary is explicit.
- Report signature/version updated. The prior BG40 R10 template remains unchanged.

## QA status
28 targeted tests passed, including duplicate station identity, worksheet note linkage, source chart immutability and control-station mapping, and inherited span/compact checks. Two-page synthetic Word layout rendered through LibreOffice and visually inspected. Synthetic test values are NOT design verification. No real project export, full-page browser, or native Kaleido graph rendering verification performed. This runtime lacks Streamlit, Kaleido and PyArrow; pinned dependencies could not be installed. test_report_compact87 collection is blocked by missing PyArrow. Full app QA and real user-project export remain release gates. Do not treat this candidate as an accepted production release or replace a deployed working version until those checks pass. A compact report may require more pages where explicit row IDs and complete notes are needed; total page reduction not established.

## Next QA gate
In an environment meeting requirements.txt: run the report/word test suite and real app Report / QA export for I-Girder and portal-frame CIP/segmental fixtures, verify all figure counts and all calculation steps against stored sources; inspect all rendered pages including long headings, figure captions and all governing ratios. Confirm no solver execution or state changes. The exact previously reported 0.204 versus 0.450 figure discrepancy has not been reproduced on its original source model.

## Repo summary
Improve BG40 Word report traceability, worksheet note references, table pagination and stored control-station presentation without changing engineering calculations.
