# SLAB.NATIVE125 — Native release acceptance kit

สถานะ: QA CANDIDATE — NATIVE BLOCKED. ไม่ใช่ Stable Release และไม่รับรองผลออกแบบ

## ขอบเขต
- เริ่มจาก ZIP รุ่น SLAB.RELEASE124 ที่ตรวจ SHA-256 ตรงกับรุ่นส่งมอบแล้ว
- ไม่แก้สมการ, production application code, project schema, solver, force source หรือ dependency pins
- เพิ่ม release runner `qa/native_release125.py` และ 6 native UI test targets รวม Deck Word จาก Analysis จริง (synthetic Excel fixture; AppTest injects เฉพาะ Service upload) และตรวจ download bytes, native PNG, editable equation, failure/review labels, stale report และไม่ rerun solver ใน Report
- ตรวจ Python 3.12, pinned dependency versions, pip check, native renderer smoke, Arrow/Word roundtrip; runner ไม่ยอมรับ missing/skipped tests, wrong JUnit identities, missing/corrupt Word หรือ renderer substitute
- แม้ scoped native gate ผ่าน ก็ยังต้อง manual browser/Word review และ real project engineering checks; ไม่เปลี่ยน stable_approval เป็น true

## Windows: ทดสอบในพื้นที่แยกเท่านั้น
1. แตก ZIP ในโฟลเดอร์ใหม่ ห้ามแทนที่ production app
2. ถ้ามี environment Python 3.12 พร้อม requirements แล้ว เปิด `RUN_NATIVE_RELEASE125.bat` (ใช้ `.qa-runtime` หรือ activated venv; หรือกำหนด `CSP_QA_PYTHON` ไปที่ interpreter ที่ต้องการ)
3. หากไม่มี environment และได้รับอนุญาตให้ติดตั้ง packages จึงเลือกใช้ `SETUP_NATIVE_RELEASE125_ISOLATED.bat` ซึ่งถามก่อนติดตั้งใน `.qa-runtime` เท่านั้น ต้องมี Python 3.12 และ package index เข้าถึงได้ ไม่เปลี่ยน system Python
4. คืน ZIP จาก `QA_NATIVE125_OUTPUT` ที่สร้างแยกต่อ run เพื่อดูผล ไม่ต้องส่งข้อมูลโครงการจริงให้ runner
5. หากต้องการตรวจเฉพาะ dependency/renderer ก่อน: `python -m qa.native_release125 --preflight-only` (exit 0 หมายถึง preflight เท่านั้น ไม่ใช่ native UI pass)

## Native execution status at delivery
Python 3.13.5, Streamlit/Kaleido/PyArrow/OSQP unavailable; Starlette/Plotly version mismatch. Gate exited 2 (BLOCKED). No native UI test or native report executed. Attempt to resolve package index for Streamlit returned no matching distribution; exact requirements unchanged. Windows BAT launchers not executed in Linux. The 49 passed tests are targeted non-UI QA (compatibility wrapper), not native execution. Previous 194 test passes remain historical evidence only. See `qa/evidence/slab_native125/`.

## Next engineering acceptance
After native test, manually review actual UI and Word on the target environment. Real Deck needs the compatible CSiBridge geometry/ULS package and separate Service forces. Check real load case coverage, nonzero shear, local transfer, fatigue, punching, biaxial cracking, actual anchorage, interface and owner requirements. I-Girder regression from 124 remains historical; this release does not rerun it or implement new loss-aware optimization. See previous native acceptance checklist.
