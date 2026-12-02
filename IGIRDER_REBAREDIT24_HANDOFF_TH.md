# IGIRDER.REBAREDIT24 — แก้ขนาดเหล็กหลัง Auto perimeter และขยายสัญลักษณ์

Baseline: concrete-section-pro_IGIRDER-SLSIMPORT23.zip
Baseline SHA-256: 77eb07edc6e2e58cf848b77124eb6e388fda461a443361aeba545186331df8cc

## วิธีใช้

1. Sections → Rebar → Longitudinal Rebar
2. เลือก Auto perimeter layout แล้วกด Apply generated perimeter layout to Rebar table
3. ใน Final longitudinal rebar table แก้ Bar Size ของแต่ละแถว เช่น DB25 ผิวบน, DB32 ผิวล่าง และ DB16 ที่ web
4. แอปอัปเดต Diameter_mm, Material, As และรูปตามค่าที่แก้ ไม่ต้องกด Apply ซ้ำ
5. ใช้ Rebar symbol size (display only) ปรับความชัดในรูปได้ ค่าเริ่มต้นใหญ่ขึ้นจากเดิมและเข้มขึ้น
6. กลับไป Analysis และกดคำนวณใหม่เมื่อเปลี่ยนเหล็ก

## การเปลี่ยนแปลง

- แยกตารางสุดท้ายเป็นตารางเต็มความกว้าง พร้อมวาง Bar Size ไว้ก่อนพิกัดเพื่อแก้ได้สะดวก
- ระบุว่าตาราง Generated layout เป็น read-only preview ส่วนตารางสุดท้ายเป็นข้อมูลที่แก้ไขและใช้วิเคราะห์
- เพิ่ม longitudinal editor callback เพื่อเก็บค่าแก้ครั้งแรกก่อน navigation/save และหมุน editor key ป้องกัน cumulative patches ซ้ำ
- ขนาดเหล็กแต่ละแถวคงอยู่หลัง rerun/navigation และใช้ Project JSON save/load เดิม
- การเปลี่ยนขนาดคงพิกัดเดิม ผู้ใช้ต้องทบทวน cover และ clear spacing ตามเส้นผ่านศูนย์กลางใหม่
- สัญลักษณ์หน้าจอเริ่มที่ 8 px สำหรับ DB16 (เดิม hover marker 4 px, opacity 0.35) และแปรตามขนาดเหล็กจริง เช่น DB32 16 px; มี slider 4–12 px อ้างอิง DB16
- วงกลมขนาดจริงในหน่วย mm ยังคงเดิม สัญลักษณ์ขยายเป็น display-only พร้อมคำอธิบายและ hover; shared Section Builder/Prestress preview เดิมไม่เปลี่ยน
- เพิ่มความสูง longitudinal preview จาก 390 เป็น 470 px และเผื่อขอบแกน

## ขอบเขต

ไม่เปลี่ยนสมการวิศวกรรมหรือสูตรกำลัง ULS/SLS ไม่เพิ่มการจัดเหล็กหรือย้ายพิกัดอัตโนมัติหลังแก้ขนาด ไม่เพิ่ม result-cache persistence ไม่แก้ schema/กลไก Project JSON ไม่ deploy/push repository
กฎ Material เดิมยังใช้: DB10–DB28 = SD40, DB32 = SD50; ใช้ Custom สำหรับค่าที่ต่างจากฐานข้อมูล
ผลเดิมจะถูกปฏิเสธด้วย existing input hash เมื่อขนาดเหล็กเปลี่ยน ต้องคำนวณใหม่ตาม workflow เดิม
Cover/spacing ในคำอธิบายเป็นสิ่งที่ต้องตรวจต่อ ไม่ได้เพิ่ม code certification สำหรับระยะหุ้มหรือ clear spacing ใน milestone นี้

## Verification

101 passed / 0 failed / 0 skipped จาก targeted + regression 10 modules บน Streamlit จริง 1.61.0 (ไม่ใช่ full repository suite)

- New 6 tests: ขนาดผิวบน/ล่างต่างจาก web, พิกัดและ As ถูกต้อง, first-edit commit, sequential edits/add/delete, คง manual overrides, JSON roundtrip และ ULS hash invalidation
- AppTest frontend widget events: Apply → เปลี่ยน DB32 → เปลี่ยน DB25 → slider → เปลี่ยนหน้า → กลับมา ค่าคงอยู่
- app.py จริง: แก้เหล็ก → Result Summary → Report / QA → Sections ไม่เรียก strength solvers และไม่เปลี่ยน loads
- Regression ครอบคลุม Rebar, Auto perimeter, Transverse editor commit, Railway U-Girder flag sync, SLSIMPORT23 และ ENDSIMPLE22
- ตรวจรูปหน้าตัดจาก production preview ที่เรนเดอร์ด้วย Plotly/Kaleido แล้ว; การตรวจ full-page browser screenshot ทำไม่ได้ใน environment นี้ เพราะ browser เข้าถึง local server ไม่ได้ (connection refused) จึงไม่อ้างว่า visual QA ทั้งหน้าผ่าน
- ปรับ source-text assertion เก่า 1 จุดใน test_rebar_layout ให้ตรงข้อความ shared-bar ownership ที่มีอยู่แล้วใน baseline; ไม่ลดเงื่อนไขตรวจจริง
- Compile app.py, modified production module และ new test ผ่าน
- มี dependency/deprecation warnings ตาม qa evidence ไม่ใช่ test failure

## Repo summary

Allow reliable per-row longitudinal bar-size edits after Auto perimeter Apply, widen the final table, and enlarge display-only rebar symbols without changing engineering calculations.
