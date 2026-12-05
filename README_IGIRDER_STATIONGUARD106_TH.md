# IGIRDER.STATIONGUARD106 — QA hotfix

Baseline: IGIRDER.SLSIMPORT105 (SHA-256 recorded in CURRENT_RELEASE.json).

## ปัญหาที่แก้
Construction Flexure เรียก at_station จาก CSI reference decorator ก่อนเข้า solver; หาก Loads span เป็น 25 m แต่ custom physical ends ยังเป็น 0–20 m จะเกิด ValueError. กรณีดังกล่าวเป็นการจำลองจาก JSON เดิมและ traceback ไม่ใช่การยืนยันค่าของโครงการปัจจุบัน.

- ตรวจทุก station ก่อน Construction / Final Composite Flexure และก่อน direct Flexure reader dispatch.
- ระงับ calculation ทั้งชุดเมื่อมี station นอกช่วงหรือไม่เป็นตัวเลข; แสดงช่วง physical ends, Loads span และตัวอย่าง station ที่ไม่ถูกต้อง.
- ไม่ตัด ไม่เลื่อน ไม่ clamp station; ไม่แก้ custom ends และไม่สร้างผล PASS ทดแทน. ไม่เปลี่ยน SLS import, loss solver, engineering equations หรือ JSON schema.
- กรณีจริงที่ปลายคานตรงกับ 0/L ให้เลือก Sections → Solid End Sections → More end-section options → Use full Loads span for girder ends. กรณีมี offset จริงให้ตรวจ axis และ custom physical ends; automatic construction simple-span model ต้องสอดคล้องกับ physical girder.
- ขอบเขต hotfix คือ Flexure station mismatch ไม่ใช่การรับรองทุก geometry/input error หรือการเพิ่ม physical-end SLS section model.

## Verification
112 passed, 5 skipped, 1 deselected, 8 warnings (final scoped run). New station guard tests verify 20→25 m mismatch, custom offsets, non-finite rows, valid geometry and actual construction-flexure solver, unchanged duplicate stations, and blocked final-member path. Real private Excel workbook regression reads 348 SLS rows; workbook not included in source. Runtime missing Streamlit; prior attempts at UI tests/collection failed on streamlit.testing import, not a completed UI verification. No Cloud deployment or stable approval.
