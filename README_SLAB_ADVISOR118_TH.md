# SLAB.ADVISOR118 — QA Candidate

ต่อจาก SLAB.VISUAL117 แบบไม่แก้ Solver หรือข้อมูลแรงต้นฉบับ

Analysis → Deck slab → Reinforcement → Find reinforcement alternatives → Calculate reinforcement alternatives

- ทดลอง catalogue DB12/16/20/25/28/32; spacing ใหม่ 50–300 mm, increment 25 mm. Current และ spacing proposal เดิมเป็น reference ที่อาจอยู่นอก grid
- ทดลองเฉพาะ mat ที่มี ratio เกินเกณฑ์ก่อน แล้วทดลอง diameter families; seed จากผลเดิม แต่ทุก candidate ที่ผ่าน geometry/clear spacing ถูกคำนวณใหม่ด้วย directional section checks และ nominal N–M field solver
- คง cover เหล็กขวางด้านนอก; ปรับระดับเหล็กตามยาวตามเส้นผ่านศูนย์กลางเหล็กขวาง; ตรวจ inner gap กับ thickness จริง
- ทุก retained source record และ available in-scope support-face sample สำหรับ directional check; nominal N–M field ใช้ retained native records เท่านั้น; excluded/missing ยังคง review
- แยกผล runtime จาก production, project JSON, Summary และ Report; reset เมื่อโหลด project ใหม่; no automatic apply
- Ranking: numeric limits first, then nominal reinforcement mass, then number of changed mats. Lowest known utilization also shown. No claim of global optimum or full deck acceptance. Budget ≤24, additionally limited by source-row count. Mass uses 7850 kg/m³, excluding laps/waste. 
- Existing AASHTO LRFD 9th Edition 2020 equations unchanged; no new code concessions.

## QA
68 scoped non-native UI tests passed, py_compile passed. QA synthetic 160-element/640-row replay: 19 alternatives including current, 16 re-solved, 3 rejected clear spacing; 9 within known numeric limits, all REVIEW REQUIRED. 10,240 native row-candidate checks per solver route. Synthetic replay zero transverse shear, no support-face samples; separate imported fixture tests retain unresolved support-face samples. Not actual project deck. Native Streamlit UI and Word export not verified. No new crack control/fatigue/punching/interface/development/local transfer or combined N–M–V verification. No force redistribution from new stiffness; actual deck design remains review.

See qa/evidence/slab_advisor118/ for reproducible tests and comparison CSV. Next milestone: reinforcement zoning with native governing envelopes and zone transition/anchorage review.
