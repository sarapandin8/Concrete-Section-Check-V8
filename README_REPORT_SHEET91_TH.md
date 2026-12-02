# Concrete Section Pro REPORT.SHEET91

หน้า **Report / QA** ใช้แบบแผ่นคำนวณเป็นค่าเริ่มต้นของ Word โดยใช้หัวกระดาษ รูปแบบหน้า สไตล์ และธีมของ BG40 R10

- จัดสมการตามกรณีตรวจและสถานี แสดงข้ออ้างอิง สมการ การแทนค่า และผลตามลำดับ สมการเป็นวัตถุ Word ที่แก้ไขได้
- แผ่น ULS ของ I-Girder ที่มีรูปหน้าตัดจากผล Analysis แสดงข้อมูลนำเข้าคู่กับรูปของกรณีและสถานีเดียวกัน ผลตรวจย่อยแยกจากสถานะรวมของต้นทาง
- ย้ายตารางนิยามตัวแปร ร่องรอยการพัฒนาแรง และข้อมูลอ้างกลับของกรณีควบคุมไปภาคผนวก ส่วน ZIP หลักฐานต้นทางเลือกสร้างได้แยกจาก Word
- กราฟแนวยาวใช้ช่วง 0–L จาก REPORT.SPAN90 และแสดงช่องว่างตามข้อมูลของแต่ละเส้น สูตรวิเคราะห์ ผลตรวจ และสถานะวิศวกรรมใช้ค่าจาก Analysis

## ติดตั้งและเปิดรายงาน

ใช้ **concrete-section-pro_REPORT-SHEET91.zip** สำหรับโปรเจกต์เต็ม หรือแตก **PATCH_REPORT_SHEET91.zip** ทับโฟลเดอร์ REPORT.SPAN90 ที่มี `app.py` เปิดโปรเจกต์ รัน Analysis สำหรับรายการที่ต้องการ แล้วกด **Report / QA → Create Word report → Download Word report (.docx)**

## Repo summary

Render BG40 Word reports as case-based design worksheets with governing sections, editable equations, and stored check results.
