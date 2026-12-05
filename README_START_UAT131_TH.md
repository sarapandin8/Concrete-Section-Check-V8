# Concrete Section Pro — UAT131 / SLAB.RELEASE130

ชุดทดลองใช้งานจริง (UAT) สำหรับรุ่น 130 ไม่ใช่รุ่น Solver ใหม่ ไม่ใช่ Stable Release
ไฟล์เดิมทุกไฟล์จาก ZIP รุ่น 130 คงเดิมทั้ง bytes; เพิ่มเฉพาะตัวเปิดแอปในเครื่อง, QA inputs, ผลอ้างอิง, test และคู่มือ ไม่มีการติดตั้งหรือ Deploy อัตโนมัติ

## เริ่มต้น — ใช้พื้นที่แยกจาก Production เท่านั้น

1. แตก ZIP ลงโฟลเดอร์ใหม่ เช่น `CSP_UAT131` ห้ามเขียนทับ Production, สำรอง Project JSON จริงไว้ก่อน
2. หากใช้งาน local Windows อยู่แล้ว ให้เปิด `START_UAT131_LOCAL.bat` โดยใช้ environment Python 3.12 ที่ตรง `requirements.txt` (ใช้ `.qa-runtime` ถ้ามี หรือ activated venv หรือกำหนด `CSP_QA_PYTHON` เป็น path ของ Python ที่ได้รับอนุญาต) จากนั้นเปิด http://127.0.0.1:8513 ใน browser. ปิดด้วย Ctrl+C. หาก port 8513 ถูกใช้ ให้หยุดและตรวจสอบ ไม่ปิด process อื่น
3. หาก BLOCKED เพราะ dependency ขาด อย่าลด pin หรือแก้ Production. สามารถใช้ `SETUP_NATIVE_RELEASE125_ISOLATED.bat` เดิมได้เฉพาะเมื่อได้รับอนุญาตติดตั้ง package และมี Python 3.12; สคริปต์ถามก่อนสร้าง `.qa-runtime` และรัน Native Gate. หากใช้ Streamlit Cloud อยู่แล้ว ให้ใช้ repository/branch และ app ทดสอบแยกที่ใช้ source นี้และ requirements เดิม (เลือก Python 3.12) ห้ามแทนแอป Production. ไม่จำเป็นต้องติดตั้ง Python ที่เครื่อง Windows หากใช้ Cloud ทดสอบได้

## รอบแรก: ทดสอบด้วย QA files ที่ให้มา (ไม่ต้องใช้ข้อมูลจริง)

ไฟล์อยู่ใน `UAT131/fixtures/` ทั้งหมดเป็นข้อมูลสมมติ ไม่ใช่ CSiBridge ผลจริงของโครงการ ไม่ใช่ตัวอย่าง design ที่อนุมัติแล้ว

| ขั้น | ทำอะไรในหน้าแอป | สิ่งที่ควรได้ |
|---|---|---|
| 1 | Sidebar → Load Project JSON → เลือก `01_QA_Project_Inputs.json` → Apply Loaded Project | ชื่อ UAT131 — SYNTHETIC QA ONLY; Bridge beam/girder; ยังไม่มี shell input |
| 2 | Loads → Slab Shell Results → เลือก `02_QA_ULS_and_Geometry.xlsx` เพียงไฟล์เดียว → Import & validate shell data | IMPORTED; 2 elements, 64 ULS records; U1A/U1B/U2A/U2B; thickness 200–350 mm |
| 3 | Open Slab Reinforcement → Calculate Top slab → Review group: Reinforcement | 64 retained, 0 excluded; ตรวจรูปและตาราง ULS |
| 4 | ขยาย Service crack control · AASHTO 5.6.7 → เลือก `03_QA_Service.xlsx` → Exposure class 2; ยืนยัน basis เฉพาะชุด QA นี้ → Find integrated design alternatives | 16 Service records; target 1.00, Construction preferences enabled (100 mm, 2 sizes, 2 spacing types), ไม่ต้อง run Zoning; 24 trials, 9 eligible, 7 construction matches. Current: ULS 0.500; SLS 2.285; Preview FAIL |
| 5 | ขยาย Before / after · native N–M field maps → เลือก alternative ที่มี field → Show comparison maps | Before/After แสดงครบ; สีใช้ scale เดียวกัน; ไม่ใช่ overall D/C; ทุก shortlist ยัง REVIEW |
| 6 | Report / QA → Deck Slab — integrated design review (Word) → Prepare Deck Slab Word review → Download | เปิด Word จริง: 5 figures ในเคส uniform นี้, editable equation, Preview FAIL / REVIEW REQUIRED; ดูว่ากราฟและตารางอ่านได้ ไม่ตัดขอบ (จำนวนหน้าอาจต่างตาม renderer) |
| 7 | Save Project JSON เป็นชื่อใหม่ → เปิด session ทดสอบใหม่แล้ว Load | ULS shell inputs กลับมาโดยไม่ต้อง upload Excel ใหม่; Service ต้อง upload ใหม่ และต้อง Calculate ใหม่; ไม่ restore runtime result/Word |

หากมีปัญหาในขั้นใด ให้หยุดที่ขั้นนั้นและส่งภาพหน้าจอพร้อมข้อความ error ไม่ต้องไล่แก้ dependency/สูตรเอง

## Negative control — ทำหลังจากรอบแรกผ่าน (ใน project QA เท่านั้น)

- ที่ Analysis เปลี่ยน Service เป็น `04_QA_Service_Missing_Corner.xlsx` และ Find integrated design alternatives ใหม่: 14 records, ขาด 2 corner records, numerical shortlist withheld, 0 eligible. หากระบบแสดง PASS หรือแนะนำทางเลือกที่มีสิทธิ์ ให้บันทึกว่า FAIL
- กลับไปใช้ `03_QA_Service.xlsx` หากต้องการผลเดิม. ลองเปลี่ยน fc จาก 35 เป็น 40 MPa หรือ spacing เดิมใน QA copy แล้วเปิด Report / QA โดยยังไม่ calculate ใหม่: Word เดิมไม่ควรดาวน์โหลดได้
- ห้ามใช้ไฟล์ ULS เป็น Service; Importer ต้องปฏิเสธ

## ส่งผลกลับ — ไม่ต้องจัดทำรายงานเพิ่ม

เพียงส่งภาพหน้า Integrated Advisor (ขั้น 4) และ Word ที่ Export จริง (ขั้น 6) หรือภาพ Error แรก หากสะดวกแนบ `UAT131/RETURN_RESULTS.txt` ที่กรอกไว้. ไม่ต้องส่ง Project จริงเพื่อทดสอบ synthetic. Optional: รัน `RUN_NATIVE_RELEASE125.bat` เดิมใน environment แยกและส่ง ZIP จาก `QA_NATIVE125_OUTPUT`; gate จะระบุ release 130 เพราะ Source 130 ไม่ได้เปลี่ยน

## รอบสอง: โครงการจริง (หลัง synthetic UAT ผ่าน)

ใช้สำเนา Project JSON ของคุณ และข้อมูล CSiBridge จากโมเดลเดียวกัน: ULS shell forces, Objects And Elements - Areas + Joints, Area Assignment รวม local axes/thickness/bridge flags, Connectivity Data; เพิ่ม independent Service Element Forces - Area Shells. ใช้หน่วย kN, m; อย่าลบ units row หรือ case/step; ดู `CSiBridge_Deck_Slab_Export_Checklist.txt`. เลือก Service combinations และ Exposure Class ตามข้อกำหนดจริง ไม่ใช้ assumption QA. ไม่จำเป็นต้องส่งข้อมูลที่เป็นความลับออกจากเครื่อง

## ผลตรวจจากเครื่องพัฒนา

ดู `UAT131/EXPECTED_RESULTS.json` และ `qa/evidence/slab_uat131/`. Replay ไฟล์ที่ส่งจริงผ่าน production APIs: 64 ULS / 16 SLS; ULS 0.500 / SLS 2.2848686765; incomplete Service 14 records / 0 eligible; save/load และ stale report guards ผ่าน. 39 scoped non-UI tests passed (6 new). Native runtime/Windows BAT/Word UI ยังไม่รันจริง เพราะ dependency ขาดและ version ไม่ตรง. ไม่อ้างว่าชุด UAT ผ่านแล้ว. Fatigue, punching, interface, local transfer, biaxial cracking, actual anchorage และ owner requirements ยังต้องตรวจแยก. ห้ามนำผล QA ไปใช้รับรองแบบก่อสร้าง
