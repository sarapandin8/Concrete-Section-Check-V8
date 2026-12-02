# REPORT.DOWNLOAD88

Repo summary: Make prepared report downloads run in the browser and simplify BG40 report text, source labels, and page layout.

พัฒนาต่อจาก REPORT.COMPACT87 ที่ผู้ใช้สร้าง Word ได้แล้ว โดยแก้จังหวะ Download, ข้อความรกในรายงาน และพื้นที่หน้า Report / QA

## สิ่งที่แก้

- เตรียมไฟล์ Word เป็น Blob ในเบราว์เซอร์ก่อนเปิดให้กด Download เมื่อกดแล้วไม่เรียก Python, ไม่สร้างรายงานซ้ำ และไม่ต้องขอไฟล์จาก media endpoint อีกครั้ง
- แสดง Preparing / Ready พร้อมขนาดไฟล์ และข้อความหลังเริ่มดาวน์โหลด
- เก็บ Standard download ไว้ใน Additional download — source evidence ใช้ `on_click='ignore'` ภายใน fragment; ไฟล์เกิน 16 MiB ใช้วิธีนี้โดยตรง
- ข้อมูล Report details เป็นฟอร์มเสริม กรอกเสร็จกด Apply report details ครั้งเดียว ข้อมูลโครงการเดิมใช้เป็นค่าเริ่มต้น
- หน้า Report / QA ใช้ความกว้างพื้นที่หลักทั้งหมด และเพิ่มระยะด้านบนให้พ้นแถบเครื่องมือ Streamlit; ปรับขอบด้านข้างตามขนาดหน้าจอ
- ตัดข้อความแจกแจง `Governing rows ... Case=...` ยาวซ้ำทุกกลุ่ม เหลือจำนวนแถวสั้น ๆ เฉพาะตารางที่ยังใช้
- ย่อชื่อ CSI case เป็น `U1A · Max/After · set 1 [S01]` โดยยังแยก case, Max/Min, Before/After และ set; ชื่อไฟล์ สมาชิก และแหล่งข้อมูลเต็มแสดงครั้งเดียวในทะเบียน S01/S02 ท้ายเล่ม
- ตัดตารางแรงตามสถานีและตารางผลตามแนวคานที่ซ้ำกับกราฟและรายการคำนวณควบคุม เมื่อบทนั้นมีทั้งกราฟและรายการคำนวณอยู่แล้ว
- ลดการแสดง source file/sheet/hash ซ้ำในรายการ input แต่เก็บแรง ตัวเลข หน่วย สมการ การแทนค่า ผลคำนวณ coupling และข้อจำกัดขอบเขตไว้
- เก็บข้อมูลต้นทางครบใน optional source evidence; ไม่สร้าง archive นี้พร้อม Word โดยอัตโนมัติ

ผล FAIL / REVIEW / STALE และ missing checks ยังคงอยู่ ไม่ปรับเป็น PASS เพราะส่งออกรายงานสำเร็จ ไม่แก้ solver, สมการวิศวกรรม หรือโครงสร้าง Project JSON

## ข้อค้นพบเรื่องความช้า

ไฟล์ที่ผู้ใช้ส่งมามีขนาด 4,080,087 bytes ประมาณ 3.89 MiB จึงยังสรุปไม่ได้ว่าขนาด Word เป็นสาเหตุหลักของการค้าง รุ่น COMPACT87 ตั้ง `on_click='ignore'` อยู่แล้ว

ระหว่างตรวจหน้าแอปจริงพบ Connecting และ console error `DoInitPings timed out` ซึ่งสนับสนุนว่าการเชื่อมต่อ/session เป็นปัจจัยร่วมได้ แต่ไม่ใช่หลักฐานยืนยันสาเหตุของทุกครั้ง รุ่นนี้ทำให้การกดปุ่มหลักใช้ไฟล์ที่ถึงเบราว์เซอร์แล้ว ระยะเวลาโหลดไฟล์ครั้งแรกและการเชื่อมต่อ Streamlit Cloud ยังขึ้นกับเครือข่ายและเซิร์ฟเวอร์

ตัวปุ่มใช้ public Streamlit v2 component, โค้ดคงที่ และส่ง bytes เป็น data ไม่มีบริการภายนอก รับไฟล์ไม่เกิน 16 MiB ผ่านช่องทางนี้เพื่อลดการใช้หน่วยความจำฝั่งเบราว์เซอร์

## Word ฉบับย่อจากไฟล์จริง

ไฟล์ประกอบ `Concrete_Section_Pro_Report_Compact88.docx` เป็นสำเนาปรับการนำเสนอจาก Word ที่ผู้ใช้ส่งมา ไม่ใช่การรันวิเคราะห์ใหม่:

| รายการ | เดิม | ฉบับย่อ |
|---|---:|---:|
| ตัวอักษรในข้อความและตาราง ไม่รวม native math | 368,849 | 83,175 |
| ย่อหน้าที่ยาวที่สุด (ตัวอักษร) | 11,084 | 473 |
| ตาราง | 60 | 48 |
| รูป | 57 | 57 |
| Native equations | 238 | 238 |

ข้อความลดลงประมาณ 77%; ขนาดไฟล์ยังใกล้ 4 MB เพราะเก็บรูปทั้งหมดไว้ Render ตรวจได้ 62 หน้าใน LibreOffice จำนวนหน้าใน Microsoft Word อาจต่างเล็กน้อยตามฟอนต์และโปรแกรม

ตรวจแล้ว native math text, ไฟล์ภาพทุกไฟล์, styles.xml และ theme1.xml ตรงกับต้นฉบับ ส่วน provenance ที่อ้าง REPORT.COMPACT87 และ stored result signature ในสำเนานี้ยังคงเป็นของต้นทาง ไม่อ้างว่ามีการคำนวณหรือยืนยัน currency ใหม่ กราฟฝังเดิมยังเป็นภาพต้นฉบับ; กราฟที่สร้างใหม่จากแอปใช้ชื่อกรณีโหลดแบบสั้น

## การตรวจสอบ

- ชุด regression รายงานผ่าน 234 tests (มี pandas FutureWarnings เดิม 6 รายการ)
- หลังปรับ metadata filtering และเพิ่ม test ตรวจซ้ำ download88 / compact87 / runtime83 ผ่าน 29 tests
- ใช้ Streamlit AppTest กดสร้าง Word ผ่าน renderer จริงครบ 7 workflows; ตรวจไฟล์ download ตรง artifact, รูปครบ, native equations, styles/theme และเปิดหน้าเดิมซ้ำ 3 ครั้งโดยไม่ rebuild; ปิด solver ด้วยตัวดักระหว่างสร้างรายงาน
- รัน I-girder ซ้ำหลังแก้ presentation รอบสุดท้าย ส่วนอีก 6 workflows ตรวจในรุ่น DOWNLOAD88 ก่อนปรับการซ่อน metadata/table ซ้ำครั้งท้าย
- ทดสอบ JavaScript ของปุ่มด้วย bytes ของ Word จริงใน Node: Blob ตรงไฟล์ต้นฉบับทุก byte, กดแล้วไม่มี backend callback และ cleanup คืน object URL; เป็น logic test ไม่ใช่ผลวัดเวลาดาวน์โหลดบน Chrome หรือ Streamlit Cloud
- ตรวจ render Word ฉบับย่อทุกหน้า 1–62 และตรวจขอบเขตข้อความใน PDF
- ตรวจ ZIP, SHA256 และ overlay PATCH ทับ baseline ให้ตรง full ZIP ทุกไฟล์

ยังไม่ได้ deploy รุ่นนี้หรือยืนยันความเร็วหลังดาวน์โหลดผ่าน Streamlit Cloud จริง Browser ของผู้ใช้ไม่สามารถเข้าถึง local preview ในเครื่องทดสอบได้

## นำขึ้นใช้งาน

1. สำรอง repository เดิม
2. ใช้ full ZIP แทน source เดิม หรือแตก PATCH ทับ repository ที่เป็น REPORT.COMPACT87 โดยให้ `app.py` อยู่ระดับเดียวกับเดิม อย่าสร้างโฟลเดอร์ซ้อนเพิ่ม
3. อัปเดต repository ที่ Streamlit Cloud ใช้ deploy ตามวิธีเดิม รุ่นนี้ไม่เปลี่ยน requirements หรือ Python version
4. เปิด Report / QA ตรวจ caption `REPORT.DOWNLOAD88`
5. กด Create Word report รอปุ่มขึ้น Ready แล้วกด Download Word report (.docx)
6. ถ้า browser จำกัดการดาวน์โหลด ให้ใช้ Standard download ใน Additional download — source evidence

PATCH ใช้กับ baseline ZIP SHA256:

`fbe60f547b591d3abfa34f2ffdeeddf524b9eb4ccf7e27bbcccb5544f6dafc94`

ไฟล์ `REPORT_DOWNLOAD88_Verification.json` ที่ส่งมาพร้อมกันระบุรายการไฟล์ที่เปลี่ยน SHA256 ผลตรวจ และข้อจำกัดของการทดสอบ
