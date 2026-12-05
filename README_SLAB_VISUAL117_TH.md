# SLAB.VISUAL117 — Local source inspector

QA Candidate ต่อยอด ZIP IGIRDER-GRID115-SLABSMOOTH116-QA โดยไม่เปลี่ยนสมการหรือ Production Solver

- เปิด Analysis / Deck slab / Slab Reinforcement / N–M field research workspace เดิม และ Calculate Slab Reinforcement ก่อน
- เลือก Result, Load case, Nominal review basis และเปิด Inspect local section / source record
- คลิกจุดกลาง element หรือเลือก Element จากรายการ ระบบเริ่มที่ source record ของ envelope หากจับคู่ตัวตนได้ตรงกัน แล้วเลือก Joint / Case / Step ได้เอง
- รูปตัดตามแนว L/T เป็น representative 1 m strip ใช้ local thickness, bar diameter, spacing, depth จากผลคำนวณที่จัดเก็บไว้ ไม่ใช่แบบจัดวางเหล็กเต็มความกว้างหรือผล section-cut integration; phase ของลวดเป็นภาพประกอบ
- ดู As required / provided และ D/C แยก 4 mats ณ source record เดียว; ตาราง concurrent signed actions และ check ledger พร้อม CSV ใน expander
- ป้องกันการใช้ selection จาก input hash/case/view เดิม; ไม่อ่านค่าจาก smoothed pixel; missing/excluded/incomplete/REVIEW ไม่ให้เครดิตเพิ่ม
- แก้ source step identity ของ required-As envelope ให้ตรงกับ row ที่ให้ As สูงสุด
- ไม่มีการเปลี่ยน Project JSON, cache persistence, ULS/SLS solver หรือ export/report

## QA
53 scoped non-UI tests passed (5 new + 48 regression), using existing test-only Streamlit import stub. Initial plain pytest collection failed because Streamlit is absent; reproducible wrapper in qa/evidence/slab_visual117/run_nonui_tests.py. Compile app and modified modules passed. Chromium standalone synthetic QA (160 elements/640 corners), two Plotly figures, real click selected E09-01 with correct identity, zero JS errors. Not a native Streamlit screenshot or verified end-to-end Streamlit event integration. No actual project deck shell package tested. No final slab design certification. Inspector currently in the nominal N–M research view only, not all deck slab checks or four-mat map click targets. The QA HTML is not a second app; it only verifies Plotly rendering and selection payload. Production uses selectbox fallback. Next: slab advisor on current design route, then full-width section review and native UI verification.
