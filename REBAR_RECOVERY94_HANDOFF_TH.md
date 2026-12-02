# REBAR.RECOVERY94 — คืนฐานรุ่นปัจจุบัน พร้อมแก้เหล็กตามที่ขอ

## สาเหตุและการแก้ไข

REBAREDIT24 ถูกสร้างจาก SLSIMPORT23 ซึ่งเป็นไฟล์เก่าใน project sources แทนฐาน REPORT.READABLE93 ที่พัฒนาต่อแล้ว จึงไม่มีโมดูล Shell/Slab และงานแก้ไขระหว่างรุ่น 25–93 ในไฟล์ส่งมอบนั้น การตรวจว่าแอปไม่เคยมี Deck slab จากไฟล์ 24 จึงไม่ถูกต้อง

รุ่นนี้ใช้ concrete-section-pro_REPORT-READABLE93.zip ที่ค้นคืนจากไฟล์เดิมของผู้ใช้เป็นฐานเต็ม และนำเฉพาะ rebar-page patch ที่ขอไปใช้ ตรวจแล้วว่า rebar_page.py ก่อนแก้ในรุ่น 93 ตรงกับต้นฉบับ 23 ทุก byte จึงไม่มีการทับการพัฒนา rebar ที่ใหม่กว่า

Baseline SHA-256: 8f621ae95775c4496fb2468d7c2b702a9eeb847525fe0bc3a80fcc755341eecf

## ตำแหน่งโมดูลพื้น

เลือก workflow Bridge Beam / Girder — RC / Prestressed Member

- Loads → Slab Shell Results → Import & validate shell data
- Analysis → Slab Reinforcement → Calculate Top slab
- Loads → Girder Forces ยังคงเป็นข้อมูลแรงคานแยกจากแรง Shell

รองรับชุด native exports เดิม: Element Forces - Area Shells, Objects And Elements - Areas/Joints, Area Assignments/Local Axes/Thickness, Connectivity Data/Joint Coordinates ตาม checklist ในแอป

ค่าที่นำเข้าเก็บ F11/F22/F12/M11/M22/M12/V13/V23 และ local axes/geometry/thickness ตามแถวต้นฉบับ โดยใช้เงื่อนไข source และขอบเขต component checks เดิมของรุ่น 93 ไม่มีการเพิ่มคำรับรอง full deck acceptance

## การแก้เหล็กที่คงไว้

Sections → Rebar → Longitudinal Rebar → Auto perimeter layout → Apply แล้วแก้ Bar Size แยกแต่ละแถวใน Final longitudinal rebar table ได้ เช่นผิวบน/ล่างต่างจาก web

- ตารางสุดท้ายเต็มความกว้างและวาง Bar Size ไว้ก่อนพิกัด
- บันทึกค่าแก้ครั้งแรกผ่าน callback และคงค่าหลัง navigation/JSON roundtrip
- สัญลักษณ์เหล็กใหญ่/เข้มขึ้น มี slider แบบ display-only และแปรตาม diameter จริง
- พิกัดและเส้นผ่านศูนย์กลางจริงยังเป็นข้อมูลคำนวณ ต้องตรวจ cover/spacing ใหม่และกดคำนวณเมื่อเปลี่ยนเหล็ก

## ขอบเขตการรักษาฐาน

app.py, navigation, Shell import, slab resistance, girder ULS/SLS, deflection, punching, project I/O และ report production modules ใช้ไฟล์จาก REPORT.READABLE93 เดิมครบทุก byte ยกเว้น production rebar_page.py ที่เป็นขอบเขตคำขอ

ไม่มีการแก้สมการวิศวกรรม ไม่เพิ่ม result-cache persistence ไม่เปลี่ยน Project JSON schema และไม่ได้ deploy/push repository

ผลจับเวลาประสิทธิภาพจากฐาน SLSIMPORT23 ก่อนพบปัญหานี้ ไม่ใช่ benchmark ของ REPORT.READABLE93/RECOVERY94 ต้องประเมินบนฐานปัจจุบันใหม่ก่อนตัดสินใจปรับความเร็ว

## Verification

รายละเอียดผลสุดท้ายอยู่ใน qa/evidence/rebar_recovery94/verification.xml และ verification.json ชุดทดสอบครอบคลุมการแก้ rebar, first edit, JSON, input-hash invalidation, native Shell import, static StepType, slab calculation/proposal, punching/local checks และ Word report worksheet/span

เพิ่ม integration test app.py จริง: แก้ขนาดเหล็ก → Loads / Slab Shell Results → Open Slab Reinforcement → Calculate Top slab → Summary → Report → Rebar โดยข้อมูลแรง Shell และค่าขนาดเหล็กยังเดิม พร้อมห้ามการอ่าน Excel ซ้ำจาก navigation

ปรับ test_slab_top65_ui เดิมให้ตรวจหน้า Report แบบ compact ตาม REPORT.READABLE93 และตรวจ stored slab summary โดยตรง แทนการบังคับให้ข้อความผลพื้นปรากฏบนหน้า landing ของ Report ทุกครั้ง ไม่เปลี่ยน production report

ตรวจด้วย AppTest บน Streamlit จริงและตรวจ preview plot ที่ใช้ patch เดิมแล้ว ยังไม่อ้าง full-page browser visual QA เพราะ browser เข้าถึง local server ไม่ได้ใน environment นี้

## Repo summary

Restore the REPORT.READABLE93 baseline with CSiBridge shell/slab design and reporting, retaining per-bar size editing and enlarged rebar previews.
