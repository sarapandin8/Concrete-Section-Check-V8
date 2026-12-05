# IGIRDER.MODELSYNC109 — QA Candidate

ฐาน: IGIRDER.ULSCOVERAGE108 (ตรวจ SHA-256 ตรงกับรุ่นเดิม) ไม่ปรับสมการกำลังหรือแก้แรง CSI

- เมื่อเปลี่ยน span โดยตั้งใจ และปลายคานเดิม/ใหม่เป็น full span: ชั้นเหล็ก Deck ที่เคยยืนยัน continuity และมี cutoff ตรง 0–L เดิม จะขยาย/ลดตาม L ใหม่; reset continuity/anchorage review. รักษา custom cutoffs, offsets, strand layout และ debonding.
- โครงการที่โหลดมาแล้วมีข้อมูลขัดแย้ง (เช่น 25 m แต่เหล็ก 20 m) ไม่ถูกแก้อัตโนมัติ: Sections หรือ Analysis → ULS Strength → Full-span reinforcement / development review เสนอพิกัดที่ผู้ใช้เลือก adopt ตามแบบจริงได้. แผน shear ห้า zone ที่ต่อเนื่องและมีชื่อมาตรฐานจะรักษาความยาว support/transition จากแต่ละปลาย ปรับเฉพาะ midspan; ไม่ปรับ spacing, bar size หรือสถานะ Active.
- Flexure / V/T ใช้การยืนยัน precast ordinary bars ร่วมใน Analysis. คำยืนยันที่ขัดแย้งกันจะไม่มีเครดิตจนกว่าจะมีการยืนยันร่วมพร้อม drawing/calculation reference. ld ของแต่ละ route ยังคงแยกกัน; deck layer มีการยืนยันแยก. บันทึกและเปิด JSON จะรักษาหลักฐานเดิมก่อน reconcile.
- หลัง resize ต้องตรวจ continuity, anchorage, ผล losses และ rerun analysis; ไม่แก้ geometry หรือ forces จาก CSI โดยคาดเดา. ผล capacity unavailable ไม่ถูกเติมตัวเลข.

## QA
46 passed, 8 warnings — targeted suite, including real private 25m JSON and SLS XLSX. Source input files remain unchanged; private JSON not bundled. Four actual 25m Max rows: no equilibrium initially and after coordinates-only adoption; counterfactual precast anchorage declaration produces finite phiMn near 3123 kN-m, still not PASS. This is diagnostic, not proof that anchors exist. All loads/strand layout preserved through roundtrip.

Full broader run timed out before completion. No full-span rerun of all ULS/SLS checks; no native Streamlit or deployed UI test (runtime missing). Solver kernels and dependency files unchanged. Use as QA candidate only; inspect real drawings and repeat calculations after adopting proposed inputs. Existing staged SLS REVIEW limitation remains.

To reproduce targeted suite (PowerShell; external private test fixtures optional):
```
$env:CSP109_REAL_PROJECT_JSON = 'C:\path\I Girder 25m_Deck 300mm Final.json'
$env:CSP105_REAL_SLS_XLSX = 'C:\path\SLS_Girder Force uploaded to app_I-girder Span 25m_Exclude prestress.xlsx'
python -m pytest -q tests/test_igird_modelsync109.py tests/test_igird_ulscoverage108.py tests/test_igird_slsimport105_core.py tests/test_dirty_state.py
```
