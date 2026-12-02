# Concrete Section Pro · REPORT.COMPACT89

Word report แบบกระชับเป็นค่าเริ่มต้นในหน้า Report / QA ของทุก workflow โดยใช้รูปแบบ BG40 R10

- แสดงสูตรร่วมเพียงครั้งเดียวเมื่อสมการและข้ออ้างอิงตรงกัน ใช้รหัส F สำหรับสูตรและ C สำหรับกรณีคำนวณ แต่ละกรณียังคงตำแหน่ง ค่าที่แทน ผลลัพธ์ และสถานะเดิม
- รวมตารางแยกองค์ประกอบความเค้น SLS ตาม stage, case และ station และรวมตารางระยะพัฒนาแรงเฉพาะเมื่อค่าทุกช่องและแหล่งข้อมูลตรงกัน
- ย้ายทะเบียนข้อมูลพื้น ความครอบคลุม และรายการที่ถูกตัดออกไปไว้ใน Appendix A ข้อมูลต้นทางเต็มอยู่ในไฟล์ source evidence ที่สร้างแยกได้
- ขยายพื้นที่พล็อตแปลนพื้นและ punching ใช้สเกล X/Y ตามเรขาคณิต จัดแถบ D/C ไว้ด้านข้าง และแยก legend ไว้ใต้แกน X

ใช้ผล Analysis ที่จัดเก็บไว้ สูตรคำนวณในโปรแกรม ตัวแก้สมการ เงื่อนไขตัดสิน และ Project JSON คงเดิม ไฟล์ Word ที่สร้างเสร็จใช้กลไกดาวน์โหลดของ DOWNLOAD88 ซึ่งไม่เรียกสร้างรายงานซ้ำ

## เปิดใช้งาน

เริ่มจาก **REPORT.DOWNLOAD88** และแตกไฟล์ **PATCH_REPORT_COMPACT89.zip** ทับที่โฟลเดอร์รากซึ่งมี `app.py` หรือใช้โปรเจกต์ทั้งชุดจาก **concrete-section-pro_REPORT-COMPACT89.zip** จากนั้นนำไปใช้กับ repo ของแอปตามขั้นตอน deploy ปกติ รุ่นนี้ยังไม่ได้ขึ้น Streamlit Cloud

ในหน้า **Report / QA** กด **Create Word report** แล้วกด **Download Word report (.docx)** เมื่อไฟล์พร้อม หากต้องการข้อมูลต้นทางเต็ม ให้เปิด **Additional download — source evidence** ภายหลัง

ไฟล์ Word ตัวอย่างใช้ข้อมูลสาธิต I-Girder 20 ม. และตัวอย่างแผ่นพื้นแยกต่างหาก มีสถานะ FAIL และ REVIEW จากข้อมูลสาธิต รูปตัวอย่างแปลนพื้น 6 คานมาจากข้อมูลทดสอบกราฟอีกชุด รายละเอียดขนาดไฟล์ การตรวจ ZIP และผลทดสอบอยู่ใน **REPORT_COMPACT89_VERIFICATION.json**

## Repo summary

Compact BG40 R10 Word reports by sharing repeated calculation methods and widening deck slab plots while preserving stored engineering results.
