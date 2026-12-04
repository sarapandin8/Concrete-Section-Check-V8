# REPORT.IGIRDERPARITY101 — native export QA kit

This is **not a new production release**. Original 101 source archive SHA-256:
`93edc677081de5155c1f1c43cae0714c8b958862c9fc4a09682243eecf37daaa`.
Every original file is byte-identical; only QA scripts, tests, instructions and
current QA evidence were added. Keep the existing deployed app unchanged.

## Run one command (Windows)

1. Extract the complete archive to a separate writable folder.
2. If the pinned runtime is already available locally, double-click
   `RUN_NATIVE_REPORT_QA.bat`. The script uses the activated virtual environment,
   local `.venv` or PATH Python (or explicitly set `CSP_QA_PYTHON` to its path).
   It does not install dependencies or deploy the app.
3. **Only if local runtime is missing and you choose to install it**, run
   `SETUP_NATIVE_REPORT_QA_ISOLATED.bat`. Requires an existing Python 3.12,
   internet access and sufficient disk space. The script asks permission before
   installing the existing requirements in a separate `.qa-runtime` folder.
   It does not change the installed app or system Python. This setup path has
   not been executed on Windows or verified against the live package index.
4. Return the newest `QA_NATIVE_REPORT_OUTPUT/run_*.zip` file. A blocked run
   produces a ZIP with the reason; successful runs include the real Word
   exports and matching evidence packages. Only hypothetical archived QA
   fixtures are used. No user project file is required. Diagnostic results
   can include the Python executable path and exception details; inspect before
   sharing outside this development conversation.

Optional: `RUN_NATIVE_REPORT_QA.bat --case portal` or `--case igirder` or
`--preflight-only`. CLI: `python -m qa.native_report_gate --case both`.

## Gates and interpretation

- Version preflight (original exact pins, no dependency changes).
- Real native PNG smoke via the production isolated Kaleido worker, Arrow and
  Word image roundtrip. No fallback renderer or mock in the smoke path.
- Sequential real-runtime app report-button integration tests from 100 and 101,
  each launched in an independent Python process. Portal CIP uses eight stored
  checks from production kernels; I-girder uses two hypothetical ULS models.
- Independently parse the DOCX / Evidence ZIP rather than calling the report
  evidence builder to validate its own output. Check ZIP CRC, exact Word bytes,
  source signature, release identity, registered inline image identities,
  matching PNG bytes and SHA-256, native figure hashes and minimum native count.
- Keep report-button QA, engineering status, visual review and full Analysis UI
  verification distinct. PASS of this gate does not imply engineering PASS,
  full graphical parity against the live Analysis UI or release approval.
  Other non-native figures are listed for follow-up. This gate does not click
  through Setup/Analysis, nor solve I-girder SLS; Portal expected figure hashes
  in the inherited runner come from the report route itself, not independently
  captured live Analysis plots. Actual Word layout still needs page review.
- Each invocation creates a new output directory and ZIP to avoid stale results.
  Exit 0 = scoped gate passed; 1 = integration failed; 2 = blocked or preflight
  only (read status JSON for distinction). Windows batch execution remains untested.

## Current evidence

`qa/evidence/report101_native_gate/regression.txt`: 57 scoped tests passed
(41 inherited + 16 new gate tests), synthetic faults and archive evidence only;
not full suite. `runtime_blocked.json` records this environment: Streamlit,
Kaleido, PyArrow and OSQP missing, Plotly and Starlette version mismatches.
Native runtime smoke, native export and full-document review not run. No new
Word sample was fabricated. Stable approval remains NO-GO.
