# STRANDMATERIAL142 — Pretensioned girder material parity

ต่อยอด PROJECTLIFT.LOSSREPORT141 โดยคงเงื่อนไขยกและรูปแบบรายงานเดิม

- Dedicated precast girder strand catalog (12.7 mm / 98.7 mm² และ 15.2 mm / 140 mm²): fpu = 1860 MPa, fpy = 1670 MPa, Ep = 195000 MPa จาก module เดียว
- คงค่า rounded adopted fpy ของแอปเดิม ไม่อ้างว่า 1670 = 0.90 × 1860 (1674 MPa) พอดี ตรวจสอบ specification และ mill certificate ตามโครงการ
- Refined AASHTO loss UI ใช้ fpy จาก catalog โดยตรง; ไม่มีช่องให้กรอกซ้ำ; ดึงค่าเดิม 1580 ที่เคยอยู่ใน settings ออกจากเส้นทางคำนวณใหม่
- Dedicated girder flexure, shear/torsion development, STM tie, railway U-girder และ loss defaults ใช้วัสดุชุดเดียวกัน คงสูตรเดิม และไม่เปลี่ยน PT catalogue หรือ custom material APIs
- Legacy JSON: คง stage Pe ที่บันทึกไว้; ไม่สมมุติว่าคำนวณจาก 1580 หรือ 1670 ถ้าไม่มี audit. หาก recorded refined input ระบุ fpy ไม่ตรง ให้คำนวณ/apply ใหม่ หรือ review และ apply manual stage forces โดยวิศวกร. Historical calculation trace ไม่ถูกเปลี่ยนย้อนหลัง
- Report Chapter 1 main volume: compact schedule สำหรับ strand size ที่ใช้จริง, nominal Pu = A × fpu; Chapter 4 ยังคงใช้ stored solver inputs ใน historical substitutions โดยแจ้ง mismatch หากพบ
- Model analysis and report remain engineering-review workflows; no relaxation formula/certification change.

## QA
Two selected suites: 53 passed; 153 passed and 1 pre-existing README marker failure (baseline README does not contain the expected heading from legacy U-girder test). Five dedicated parity tests ran in both suites; 201 distinct passed. Original I-Girder 25m JSON imported; five active groups, stored layout unchanged; main Word report contains 12.7 / 98.7 / 1860 / 1670 / 195000 / 183.58. Both catalog diameters, PT fpy 1580 unchanged, refined historical mismatch and actual solver builder validated. Native Streamlit cloud deployment not tested.

Actual original model, controlled refined calculation with default coefficient settings (not newly approved model forces): using fpy 1670 rather than 1580, final Pe per strand increases ~0.349–0.365 kN. Original saved forces are not overwritten. To adopt updated calculated forces, open Prestress / Losses and calculate/apply with reviewed project assumptions, then rerun ULS/SLS and report.

Repo summary: Unify pretensioned girder strand properties
