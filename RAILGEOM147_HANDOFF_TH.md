# RAILGEOM147 — Pre-analysis U20 / SDL calculator
- เปิด Analysis → Deck slab → CSI load basis / Ballast — pre-analysis UDL + SDL calculator. ไม่ต้อง import CSI เพื่อดูตาราง.
- เลือก Girder C/L geometry (two tracks), ระบุ loaded length, deck width, C/L offsets จากขอบเดียวทั้งหมดเรียงจากน้อยไปมาก และจำนวนคานของ Track 1. Track 2 ใช้คานที่เหลือ. รองรับ 4–100 คาน, อย่างน้อย 2 คานต่อทางวิ่ง. ไม่รองรับช่วงกว้างแปรผัน, shared girder หรือทางเดี่ยวทางกายภาพ.
- ค่าเริ่มต้น 11 m / 8 girders เป็นตัวอย่าง ไม่ใช่ผลอ่าน CSI. กรอก geometry จริง. แก้ค่า SDL ตามวัสดุจริง, central ballast 0.45 m. Net ballast = 0 ใช้รูปสี่เหลี่ยมเบื้องต้นตามความกว้างแต่ละทาง. Net area และ side concrete area ที่กรอกเป็นค่าต่อหนึ่งทางวิ่ง/ฝั่งและถือว่าเท่ากันทั้งสองฝั่ง.
- Calculate / preview loads for CSiBridge: ตาราง q_eq แยกทางวิ่ง, q ที่ระบุจะใช้จริง, force ratio, SDL 5 โซน, ช่วง offset จากขอบ, line load และรูปแสดงทุกแนวคาน.
- Preview ไม่ผูก source CSI และไม่เปลี่ยน shell force. เมื่อรัน CSI ใหม่แล้วให้เลือก Equivalent train UDL in CSI, เปิด Record U20 railway load derivation in Word report แล้ว Calculate Top slab เพื่อบันทึก provenance และออกรายงาน.
- 25 m / 8 girders baseline: q_eq 29.9163, track SDL 6.9394, side SDL 13.3333, central SDL 9.0 kN/m². ตัวอย่าง 30 m / 6 girders: track widths 2.6,3.5 m, q_eq 36.7294,27.2847; SDL 18,7.1923,9,6.8857,13.8462 kN/m²; total SDL 2796 kN.
- Legacy manual equal-width records retained. Geometry mode stores governing loaded width in legacy scalar field; the actual per-track widths remain in nested layout.
- Force equivalence is not an envelope for shear/flexure/punching. Verify physical loads/material quantities, dynamic factor, track patterns, actual CSI assignments and code checks. No automatic force scaling.
- QA isolated numeric, invalid layouts, one loaded track, no-package captured UI, streaming Word two-page visual review. Full Streamlit runtime not available.
