# REBAR.ROWDELETE134 — QA candidate
Base: IGIRDER.FULLSPAN133

## วิธีใช้
เปิด START_ROWDELETE134_LOCAL.bat (หรือเปิด app.py แบบเดิมใน environment ที่ติดตั้ง requirements ครบ)
ไปที่ Rebar > Beam/Girder Shear Reinforcement Layout.
ใต้ตาราง เลือก Rows to delete (หมายเลขแถว + ชื่อ Zone + ระยะ) แล้วกด Delete selected rows.
เลือกหลายแถวได้ เช่น Row 6 ที่กรอกผิด. ไม่ต้อง Reset template.

## ขอบเขต
- ลบเฉพาะ Beam/Girder provided stirrup row ที่เลือก; ไม่มีการเพิ่มคอลัมน์หรือแก้ schema.
- คงขนาดเหล็ก, ระยะ, diameter override, ลำดับและ notes ของแถวที่เหลือ.
- บันทึกตารางใหม่พร้อม metadata ใน JSON; ลบ torsion qualification ของชื่อ zone ที่ถูกลบ (ชื่อซ้ำต้องยืนยันใหม่).
- Rotate editor revisions เพื่อไม่ให้ patch ของ row เก่ามาถูก apply กับแถวที่เลื่อน.
- ผล ULS ที่ผูกกับ layout เดิมต้องคำนวณใหม่ผ่าน input signature ที่ใช้อยู่เดิม.
- ลบทั้งหมดแล้วเป็นตารางว่าง ไม่คืน template อัตโนมัติ; coverage/readiness warning ยังคงทำงาน.
- ไม่เปลี่ยน ULS/SLS equations หรือเงื่อนไข acceptance.

## QA
28 scoped tests passed: 22 baseline regression + 6 new tests; Python compile passed.
Native Streamlit/AppTest and full engineering solver replay not executed (runtime dependencies unavailable).
