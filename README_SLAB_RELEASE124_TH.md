# SLAB.RELEASE124 — Integrated Workflow & Release Verification

สถานะ: **QA CANDIDATE / NATIVE RELEASE BLOCKED** ไม่ใช่ Stable Release และไม่ใช่การรับรองผลออกแบบก่อสร้าง

ฐาน: concrete-section-pro_SLAB-REPORT123-QA.zip, SHA256 2ffb084140f3dc18bdddb06556e4fc76bacbb678e05aff62b08b3a4717a24ac5 (ตรวจตรงกับไฟล์จริง)

## Scope
- เพิ่ม fail-closed cross-bank coverage ให้ Integrated Advisor และ zone service recheck ตรวจ Area/Element/Joint, X/Y และความหนาของ native corner โดยไม่บังคับ Case/Step ของ ULS/SLS ให้ชื่อเหมือนกัน
- Geometry ที่ไม่ตรง, ค่าไม่ finite, ID ซ้ำขัดกัน หรือ coverage ไม่ครบ จะไม่ได้เข้ารายการ numerical shortlist; ผลที่คำนวณได้ยังแสดงเป็น REVIEW/FAIL ไม่ใช้แก้แบบอัตโนมัติ
- เปลี่ยน version ของ Integrated study เพื่อไม่ให้ report รับ evidence จาก gate เก่า; ตรวจ version เพิ่มใน report builder
- แก้ regression test 110 ที่คาดข้อความ `span change` แบบเดิมให้รองรับข้อความ `span or strand layout change` จาก 115 เท่านั้น ไม่แก้ logic ของ Pe gate
- ทดสอบ workflow จากไฟล์ Excel QA ที่ importer อ่านได้จริง: 64 ULS / 16 Service records, ULS baseline D/C 0.500, SLS 2.2848686765, Preview FAIL. Export test ใช้ภาพ placeholder ใน renderer injection เพื่อทดสอบ document structure/trace only ไม่ใช่ native chart export. ตรวจเปลี่ยน fc, Save/Load แล้วผลเดิมไม่ถูกนำมาใช้ และ ULS recalc ตรงกัน
- ไม่มีการเปลี่ยน engineering equations, Project JSON schema, dependencies, หรือ result persistence; ไม่มีการแก้ไฟล์แรงหรือ project จริง

## QA evidence
- `qa/evidence/slab_release124/pytest_deck.txt`: 137 passed, 2 native UI tests deselected
- `pytest_igird_stage.txt`: 11 passed (Master Grid, stage checks, span/Pe review)
- `pytest_igird_import.txt`: 46 passed, 8 warnings (includes real 25 m project and service workbook via environment variables)
- `native_preflight.txt`: BLOCKED; missing Streamlit/Kaleido/PyArrow/OSQP and mismatched Starlette/Plotly. No full suite or native UI/Word pass claim.
- `native_acceptance.md`: next deployment gates. `native_preflight.py` checks native dependencies and renderer without a stub. It is a smoke gate, not an engineering acceptance test.
- Reproduce non-UI with `python qa/evidence/slab_release124/run_nonui.py -q -p no:cacheprovider <test files>`; use native pytest for UI. Real I-girder tests require external files via CSP109_REAL_PROJECT_JSON and CSP105_REAL_SLS_XLSX (not bundled).

## Limitations / decision
137+57 = 194 selected non-UI tests, not full suite. Synthetic Deck data only. No new native render (123 document layout evidence retained). Native UI tests and real Deck engineering validation remain open. Keep established production release; use 124 only for isolated QA. Service input and analysis results are not persisted by design. Fixed-Pe alternatives, partial design code scope, fatigue, punching, interface, biaxial cracking and actual anchorage remain separate.
