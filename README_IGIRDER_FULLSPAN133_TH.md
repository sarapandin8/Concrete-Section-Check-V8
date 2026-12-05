# IGIRDER.FULLSPAN133 — QA candidate (2026-12-05)

## เริ่มทดสอบ
เปิด START_FULLSPAN133_LOCAL.bat ใน isolated runtime ที่ติดตั้ง requirements เดิมแล้ว
เปิด http://127.0.0.1:8515 และนำเข้า JSON 25 m เดิม ไม่ต้องสร้างโครงการซ้ำ
ตรวจ Setup = 25 m, เปิด Full-span reinforcement / development review และเลือก Adopt proposed shear / torsion zone coordinates ถ้าตรงกับแบบจริง รวมถึง deck bar proposal ถ้าตรงแบบจริง
จากนั้น Calculate Flexure, Shear, Torsion, Combined V–T และ SLS ใหม่ ตรวจทุก girder/case และ Max/Min
นำเข้า SLS deflection ของคาน 25 m ใหม่ แทนชุด 20 m เดิม (ไม่แก้พิกัดไฟล์เดิม)

## กฎการทำงาน
- Setup span เป็นแกน 0–L ของกราฟ longitudinal ULS/SLS ที่แก้ในชุดนี้; พิกัดนอก span ยังอยู่ใน audit ไม่ยืด/ย้ายแรง CSI
- เมื่อแก้ span จริง Template stirrup ห้าโซนต่อเนื่องที่ใช้ span เดิม จะรักษาช่วงปลายและ spacing เดิม พร้อมปรับ midspan; custom schedule ไม่ถูกเขียนทับ
- JSON เดิมที่ผิดสอดคล้องอยู่แล้วมี proposal แบบ one-click ไม่ต้องกรอกตารางใหม่; ตรวจแบบก่อนรับ proposal
- φMn Final Composite ที่ physical cut x=0 และ L ใช้จุดศูนย์และเส้นประละเอียดเฉพาะการแสดงผล ไม่เปลี่ยนกำลังจาก solver, D/C, FAIL หรือ gate; ไม่เชื่อมช่องว่างที่ไม่มีข้อมูล
- Shear/Torsion: เพิ่มตัวอย่างแรงภายในช่วงคร่อมจาก case เดียวกันที่ขอบโซน เพื่อคำนวณกำลังด้วยวิธีเดิมเฉพาะ diagram; ไม่ extrapolate, ไม่เพิ่มแถวตัดสิน acceptance, ไม่เติม Vn/Tn = 0
- Combined V–T และกราฟกำลัง/ตรวจสอบแสดงช่วงที่ไม่มี active stirrup zone โดยไม่แก้ status
- SLS stress: limit trace ใช้ความยาวโมเดล และรักษา stress/force เดิม; SLS Deflection: หาก service envelope ไม่ตรงกับ span แจ้ง REVIEW ไม่สร้างค่าทดแทน และไม่ปิดกั้น Transfer/Construction ที่มีผลคำนวณถูกช่วง
- ไม่เปลี่ยนสมการออกแบบ ไม่ปรับระยะ cutoffs หรือหลักฐาน development ตามแรง CSI

## JSON เดิม (source audit, not solver replay)
Model 25 m; ULS 928 rows, SLS force 348 rows. ทั้งคู่มีพิกัดรวม 0–25 m แต่แยก occurrence ตาม source.
Stirrup เดิม 0–20 m: 0–1.5, 1.5–6, 6–14, 14–18.5, 18.5–20.
Proposal: 0–1.5, 1.5–6, 6–19, 19–23.5, 23.5–25 m; spacing 70, 100, 200, 100, 70 mm ไม่เปลี่ยน
Deflection: สอง girders, 48 แถวต่อ girder, ทั้งสอง 0–20 m.
รายละเอียดใน qa/evidence/igird_fullspan133/actual_input_coverage.json

## QA
22 scoped unit checks passed (private original source read-only; no private JSON in release).
Compile check passed. Production solver replay and native Streamlit/report export not executed because required runtime dependencies unavailable. Do not use this QA candidate as construction/design acceptance.
