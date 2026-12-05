# IGIRDER.LIFTING136 — Lifting Stage decision-first review (2026-12-05)

ต่อยอด FLEXURE.LABEL135 โดยแก้เฉพาะหน้าผล SLS stress / I-Girder และตัวช่วยประเมินทางเลือก ไม่เปลี่ยนสมการคำนวณ, stress limits, loss engine, station geometry, source rows, กราฟ หรือผลที่ส่งไป Summary/Report

## เริ่มทดสอบ
- แตก ZIP ลงโฟลเดอร์ใหม่ ใช้ runtime/requirements เดิม เปิด app.py ด้วย Streamlit (หรือ START_ROWDELETE134_LOCAL.bat ตามเดิม)
- Import JSON 25 m เดิม → Analysis → SLS / Stress & Cracking → Calculate SLS Stress → Lifting
- หากเข้าหน้าผลครั้งแรกและมี stage ที่ FAIL จะเลือก stage ที่ไม่ผ่านและควบคุมโดยอัตโนมัติ (หากยังไม่มี stage ที่ผู้ใช้ขอหรือเลือกไว้)
- แถบ Lifting แสดง governing check จากทุก lifting case แม้เลือกกราฟ case อื่น
- ตรวจตำแหน่งเส้นใย, stress/limit, D/C และส่วนเกิน (MPa) แล้วดู What to review
- กด Evaluate lifting alternatives เพื่อรัน screening ที่มีอยู่ จุดตั้งค่าค้นหาทางเลือกเปิดเฉพาะเมื่อจำเป็น
- ทางเลือกที่อยู่ในช่วง input production ถูกนำมาแสดงก่อนทางเลือก near-end research; หากมีเฉพาะ near-end research จะไม่แนะนำให้นำไปกรอกตรง ๆ
- ตาราง station, รายละเอียดเหล็กและ code basis, สมการ, source audit และทุก trial ถูกพับไว้ แต่ยังเปิดดูได้

## ตัวอย่างจาก Lifting.pdf
Preview FAIL: top tension x = 23.500 m; 4.245 / 3.480 MPa; D/C 1.220; เกิน 0.765 MPa.
ผล conditional screen ในหลักฐาน QA รุ่น 113: 4.245 / 3.781 MPa, fixed-stress target 45.37 MPa (stage strength 36 MPa). ไม่ใช่ limit ที่นำมาแทนค่าเดิม และต้องตรวจสอบอายุคอนกรีต, prestress losses และ bonded ordinary reinforcement ก่อน
หากเป้าหมายเกิน specified final strength ให้พิจารณาปรับตำแหน่งยกหรือ layout ไม่ใช่แก้ค่ากำลังใน input ให้สูงขึ้นโดยไม่มีหลักฐาน

## QA
- 10 read-only unit checks: รวมตัวเลขจาก PDF, saved 25 m conditional evidence, compression sign, zero allowable, case independence, review/no approval, research guard, folding/scope.
- 28 prior scoped regression tests: end capacity, full span, row deletion.
- Syntax checked.
- ไม่ได้รัน production solver ใหม่หรือ native Streamlit ในรอบนี้ (runtime dependencies ไม่พร้อม) และยังไม่ deploy/อนุมัติใช้งานออกแบบก่อสร้าง
