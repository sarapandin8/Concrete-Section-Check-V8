# RAILOPTION148 — Optional CSiBridge load calculator
## Workflow
- Import four complete CSI exports with actual SDL, LL and required factors already present.
- Calculate Top slab directly. No additional UDL/SDL parameter is required.
- Optional collapsed Load Calculator: Preview before CSI analysis; no import necessary, no write to project.
- After the matching CSI analysis is imported, use Record actual CSI load basis only for documentation. Then Calculate Top slab to refresh the report.
- A recorded equivalent load model is not silently reassigned to new exports. Unmatched derivation is omitted from Word and marked for review.
## Scope
No change to slab design formulas, imported forces, load factors, pressure formulas, variable geometry, or source actions multiplier.
Force-equivalent UDL is not proof of equivalence for local shear/punching.
## QA
Isolated workflow, variable geometry and Word smoke, and Python syntax checks passed. Full Streamlit AppTest could not run in this environment. QA candidate.
## Repo summary
RAILOPTION148: Separate optional UDL/SDL calculator from imported slab checks and safeguard CSI load provenance.
