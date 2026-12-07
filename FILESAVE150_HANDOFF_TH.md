# FILESAVE150 — Native Save As / overwrite
Baseline: REPORTMEM149 (confirmed user screenshot). Scope: file destination only.

## วิธีใช้งาน
- Project File: กด **Save Project JSON As…** เลือกไฟล์ JSON เดิมหรือพิมพ์ชื่อใหม่ แล้วตอบยืนยัน Replace ในหน้าต่างของ Browser/Windows ถ้ามีการถาม
- เมื่อ Apply Loaded Project สำเร็จ ชื่อไฟล์ที่เปิดจะถูกใช้เป็น Suggested Name (ชื่อไฟล์ ไม่ใช่ local path)
- Report / QA: Create/Rebuild Word report ตามเดิม จึงกด **Save Word Report As…** แล้วเลือกไฟล์ DOCX เดิม
- Appendix A ZIP / Deck Slab Word supplement มี Save As ด้วย
- ปุ่ม Download เดิมยังใช้ได้เมื่อไม่รองรับ Save As; ปุ่ม Download Backup JSON ไม่ยืนยันว่าบันทึกลง disk สำเร็จ
- Native Save As ต้องใช้ browser ที่รองรับ File System Access API ใน secure context (เช่น Chrome/Edge desktop HTTPS) และอาจถูกปิดโดย browser/องค์กร
- ถ้า Word กำลังเปิดไฟล์ปลายทางและเขียนทับไม่ได้ ให้ปิดไฟล์ใน Word แล้วลองใหม่
- ไม่มีการจำ path หรือ overwrite อัตโนมัติ; Browser เป็นผู้จัดการไดเรกทอรีล่าสุดผ่าน picker ID; ต้องเลือกไฟล์ทุกครั้ง

## Safety / architecture
- Component v2 ลงทะเบียนโค้ด JS คงที่; filename และ URL ส่งเป็นข้อมูล ไม่สร้าง HTML จากชื่อไฟล์
- ใช้ session-tracked media storage ของ Streamlit ที่ใช้กับ download_button (private runtime adapter ตาม version pin 1.61.0) และส่งเพียง URL/ขนาด/hash ผ่าน component; ไม่ส่งสำเนา base64 ของ JSON หรือเพิ่มสำเนารายงาน
- ถ้า runtime adapter เสียหรือ browser ไม่รองรับ มี native download เดิมเสมอ
- ตรวจ origin, HTTP response, byte length, SHA-256 และ file extension ก่อนเขียน; browser ใช้ staged writable stream; แจ้ง Saved only หลัง close สำเร็จ
- ยกเลิกหรือเขียนล้มเหลวไม่แจ้งสำเร็จ; abort staged stream หากทำได้; commit error แจ้งให้ตรวจปลายทาง
- คง current/stale report gates, ภาพ, สูตร, source signature, memory reclaim และ JSON format เดิม
- Safari/Firefox/embedded app/enterprise policy อาจไม่รองรับ ต้องใช้ Download

## QA
- python tests/test_file_save150.py: 4 tests; browser action harness 15 scenarios (49 MiB fixture), including duplicate click, cancellation, unsupported, picker denied, wrong extension, failed HTTP, byte truncation, content corruption, locked file, write/commit error, rerun during fetch/write; JSON/DOCX/ZIP success
- 3 previous sidebar static tests: PASS
- py_compile: PASS
- Actual Streamlit 1.61.0 and Windows Chrome/Edge picker are not installed in this QA environment, so runtime adapter / native dialog need actual deployment smoke test. No assertion of actual local overwrite on user's machine.
- User smoke test: copy existing project JSON and DOCX as disposable copies; select them in Save As, confirm replacement; reopen JSON and Word, compare contents; test cancelling, locked Word file, and backup download. Keep original backup until smoke test passes.

Repo Summary:
Add native Save As for project JSON and Word reports with verified writes, overwrite selection, and download fallback.
