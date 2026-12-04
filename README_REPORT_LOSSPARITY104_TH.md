# Concrete Section Pro — REPORT.LOSSPARITY104 (QA Candidate)

ต่อจาก REPORT.TENDONPARITY103 ทั้งต้นฉบับ ไม่เปลี่ยน solver หรือ dependencies

- กราฟ Tendon force profile ในรายงานใช้ตัวสร้างกราฟเดียวกับหน้า Prestress Loss / Anchorage Set
- เมื่อเปิดหน้า Prestress Loss แอปจะส่งต่อผล Friction และ Anchorage Set ที่คำนวณอยู่แล้วให้รายงานแบบ session-only; หากเปลี่ยน input หรือโหลด JSON ใหม่ ต้องเปิดหน้า Prestress Loss อีกครั้ง
- Chapter 4 แสดงข้อมูลและกราฟของ Tendon ที่ active ทุกเส้นเมื่อครบเงื่อนไขต้นทาง ไม่เรียก solver ซ้ำใน Word export
- เป็น component preview ไม่ใช่ค่า effective prestress สุดท้าย; หากข้อมูลไม่ครบจะงดกราฟพร้อมระบุเหตุผล
- Scoped regression: 105 passed, 1 skipped, 2 warnings. Native Word export ยัง BLOCKED ตาม runtime preflight. ไม่จำเป็นต้อง deploy รุ่นย่อยนี้
- ดู docs/REPORT_LOSSPARITY104.md และ qa/evidence/report_lossparity104/
