# PROJECTLIFT / LOSSREPORT 141

Baseline: WORD.EXPORT140. Repo summary: Enforce lifting offset and detail loss report

## I-girder lifting (project drawing note 5)
- Upright, symmetric two-point lift. Each location at distance a from physical cut end, 0 < a <= 0.55 m with distinct supports. Bridge parametric I-girder settings use metres. Existing ratios outside the new project range migrate to the maximum; an already compliant ratio is preserved. Review actual insert locations. Stored distance stays fixed with span changes, and a/L is derived. Other section families retain their previous controls.
- The automatic UDL equations, station-local area integration, lift station grid, native SLS chart, all three temporary-stage advisors, and report paths share the new position. Stored SLS input bindings invalidate previous results. No imported resultant is rescaled or regenerated; imported total lifting results require source-model review.
- The project constraint is positional only, not lifting hardware/stability approval. Near-end D-regions, local shear, bursting, inserts, rigging, lateral stability and verified auxiliary reinforcement remain separate. Conditional strength trials do not apply inputs.

## Report
- Chapter 4 contains code references, method equations, representative same-group substitutions and results, and an essential input schedule. Component losses use existing recorded audits only. Newly calculated loss inputs are captured as runtime historical evidence. No new solver call in report.
- Legacy files without recorded component audits can show applied transfer-to-final force loss only; they cannot reconstruct ES, creep, shrinkage or relaxation reliably. Recalculate/apply Prestress Losses in the active session before export for complete historical input substitutions.
- AASHTO LRFD 9th Ed. §5.9.3.2.3a, §5.9.3.3 and §5.9.3.4 references were checked against the provided Section 5 PDF. The existing app uses approximations (prestress-only fcgp, post-ES input to approximate LT, positive deck shrinkage loss/repeated relaxation in the refined preview). These are disclosed; no certifying label or unrequested change to the loss solver.
- Main volume retains essential small input and governing-check tables, formula worksheets, figures; station-level and full raw data are in Appendix A. No guarantee on rendered total pages or Streamlit Cloud runtime.

## Verification
73 selected regression tests passed using the original 25 m project for available integration tests. Eight dedicated tests rerun after final formula presentation adjustments passed. Both imported girders: a=0.55 m, locations 0.55/24.45 m, lifting moment at both points -3.66856875 kN·m, midspan 1002.89259583 kN·m, free-end moment approximately zero. Native lifting stress D/C 2.77070654 (FAIL); conditional trial target 0.95 yields required 41 MPa and D/C ≈0.948 at 0.55 m, not acceptance. Existing detailing FAIL. Transfer and construction stress checks are not changed. No changes to raw CSI data. Save/reload preserves distance; native generic lifting report matches stored stresses. Compact native Word export without figures verified for real project and synthetic approximate/refined loss report traces; live Cloud export and document pagination with all figures not replayed.
