# LOSSREPORT143 — Persistent prestress loss worksheets

- Chapter 4 main report retains reviewer-sized input schedules, stored stage forces,
  governing-group equations and numerical substitutions, interval component breakdown
  for refined AASHTO, and total prestress force/loss summary. Full group records remain
  in the optional Appendix A.
- Calculate-and-use captures a loss-specific archive only: solver input snapshot,
  group/interval/summary records, applied force-state table, input fingerprint and
  integrity checksum. No ULS/SLS solver-result cache is introduced.
- Project JSON preserves loss settings (including RH, ages, coefficient sources,
  coefficients and deck stress effects), matching loss archive and applied Pe.
  Current archives are restored without recomputing or changing force inputs.
- Changed material, section geometry, span, concrete unit weight, strand groups,
  stage Pe, code or loss settings invalidate the input binding; stale or invalid
  component results are not presented as current, and Analysis requires review/apply.
- New project load clears prior loss widget/runtime state; manual/percentage apply
  supersedes the code-loss evidence. A legacy JSON without the component records
  cannot reconstruct the historical loss components: calculate/apply reviewed
  losses once, rerun Analysis as necessary, Save JSON, then export.
- AASHTO approximate method remains a combined time-dependent loss calculation,
  not an invented independent creep/shrinkage breakdown. Refined calculation
  remains an engineering preview with the existing solver assumptions and code
  review limitations (including deck shrinkage sign/gain treatment, relaxation
  assumption and elastic shortening approximation); no equations in solver changed.
- Report UI and export label updated to LOSSREPORT143; cached Word from a prior
  release is not accepted as matching the current report signature.

## QA
17 targeted tests passed including approximate/refined original 25m project JSON
roundtrip, full source rows, matching stage forces, stale input/force/span,
corrupted archive, legacy project switch, and Chapter 4 Word body.
124 additional selected regression tests passed; one pre-existing failure in
test_report_compact87 (full station formula parity against compact main volume)
was reproduced independently on the unchanged STRANDMATERIAL142 baseline.
No live Streamlit Cloud deployment tested. QA example uses trial assumptions,
not approved project input or a design certification.

Repo summary: Persist prestress loss calculations and complete Chapter 4 report
