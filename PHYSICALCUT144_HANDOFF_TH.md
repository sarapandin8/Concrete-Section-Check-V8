# PHYSICALCUT144 — Final Composite Flexure
- เงื่อนไขโครงการ: 0/L เป็นผิวปลายคานจริง ไม่ใช่ bearing axes; ไม่มี extension หรือ custom cut offsets.
- ที่ exact 0/L: design Mux = 0, graphical phiMn = 0, sectional D/C = N/A, ไม่รวมใน controlling D/C. ไม่ใช่ค่ากำลังหน้าตัดจากการคำนวณหรือข้อกำหนด AASHTO สากล.
- เก็บ raw CSI force vector, source station/case/row และ original transported moment; ไม่เปลี่ยน axial/shear/torsion/construction/service/interface checks.
- หากมี end load, restraint หรือ moment transfer ต้องตรวจสอบแยกตาม model boundary conditions; ไม่ใช้สมมติฐานนี้ที่ bearing station ภายในคาน.
- ความต้านทานที่ interior คำนวณตามเดิม; gap ที่ interior ไม่ถูกกลบ. Graph/Max-Min/report ใช้ค่าศูนย์เชิงกราฟที่ cut.
- เปิด JSON เดิมแล้วกด Calculate Flexure ใหม่ (fingerprint changed).
## QA: original 25 m project
| Girder | Source | Excluded | Interior numeric | Controlling D/C | Status |
|---|---:|---:|---:|---:|---|
| Left Exterior | 464 | 16 | 448 | 0.667455 | REVIEW |
| Interior 3 | 464 | 16 | 448 | 0.613838 | REVIEW |
Other review gates remain. No design approval implied.
129 initial regressions passed; 2 superseded expectations adjusted and passed in targeted retest. Final plot retest: 16 passed, 3 optional skips. No live Streamlit Cloud test.
## Repo summary
Exclude physical cut ends from flexure checks
