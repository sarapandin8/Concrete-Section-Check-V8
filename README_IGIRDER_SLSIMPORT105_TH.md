# IGIRDER.SLSIMPORT105 — QA candidate

ต่อยอด REPORT.LOSSPARITY104 ทั้ง ZIP; ไม่ใช่ Stable release

## วิธีใช้ (Precast I-Girder: Bridge · Precast Composite Girder)

1. Sections: ตรวจ Span, Deck, Girder spacing, concrete strengths, strand layout ให้ตรงโมเดล (ไฟล์ Excel ทดสอบ 25 m; JSON ก่อนหน้าของผู้ใช้ 20 m ใช้แทนกันไม่ได้)
2. Prestress / Losses: คำนวณและ Apply Pe ทุก stage ด้วยวิธีที่เหมาะกับโครงการ; Final Pe ต้องมีค่าบวกและครบในทุก active group. ถ้ามี force-state table ใน session ต้องตรงกับ applied layout. Import ไม่คำนวณ loss ซ้ำ และไม่ได้คิด Pe จาก ULS.
3. Loads → SLS Loads: Upload CSiBridge SLS girder forces. I-girder มี native upload หลักเพียงช่องเดียว; generic stage importer ถูกถอดออกเฉพาะ preset นี้; manual stage input ที่ไม่ถูกควบคุมด้วย member bank ยังใช้ได้.
4. ค่า default: Service stage / Total SLS external loads; app adds prestress. S1A = total service (DEAD + SDL_General + LL_U20), S1C = permanent (DEAD + SDL_General), factors 1.0 ตามนิยามของผู้ใช้. หากงานอื่นนิยามชื่อไม่ตรง ให้เปลี่ยน Service case naming ใน More SLS import options. ไม่อนุมาน combo definitions หรือ Impact จากชื่อ.
5. Preview ต้องแสดงตัวเลขจริงและจำนวนแถว >0. สำหรับไฟล์ทดสอบมี 348 แถว 2 girders และ 3 case/bound groups ต่อ girder, 58 physical rows ต่อ group. ตรวจ reference point ของแรงตาม CSI model ด้วย. กด Import SLS loads, เลือก SLS girder, Open SLS analysis → Calculate SLS Stress.
6. กราฟ final service รวม Before/After ใน case เดียว โดยยังเก็บทุก cut/row; ไม่รวม Max กับ Min, ไม่ interpolate หรือเติมศูนย์; limit S1C ใช้ min(selected, 0.45 f'c) สำหรับ AASHTO preview; S1A ใช้ selected total-service profile (ไม่รับรอง Service III จากชื่อ S1A); tension ใช้ profile ที่ตั้งไว้เดิม.

## Final service preview

Default "Staged elastic preview: model SW + wet deck" ใช้ M_pre = w_pre*x*(L-x)/2 จากค่าก่อสร้างของแอป ถ้าเปิดทั้ง girder SW และ wet deck; M_post = M_CSI,total - M_pre (ไม่บวก DL ซ้ำ). Precast stress = locked stress บน precast + applied final effective Pe บน precast + post-composite stress บน transformed section. Deck stress = n*post-composite stress. Axial external N ใช้ composite basis (สมมติ N_pre=0). Legacy source rows / total with CSI prestress / disabled pre-composite options ใช้ total-only preview. More options สามารถเลือก total-resultant preview ได้.

**REVIEW** จนกว่าจะตรวจสอบว่าน้ำหนักก่อน Composite จากแอปตรงกับ CSI DEAD history รวมถึง support locations, construction sequence, actual weight distribution และ reference. ไม่ได้ reconstruct CSiBridge staged analysis จาก total export; time-dependent redistribution/shrinkage compatibility, transfer length, corner M2 stress, deflection, code-specific acceptance ยังแยกตรวจ. หากเกิน preview limit ยังคง FAIL ไม่เปลี่ยนเป็น REVIEW. No SLS external source + default zero template = automatic permanent-load preview only (ไม่รับรอง train load). ผู้ใช้ต้อง Apply losses ก่อน; ไม่มี loss solver ใหม่.

## QA / reproducibility

- `tests/test_igird_slsimport105_core.py`: pure parser, exact source function bodies with controlled UI inputs, actual stress/station kernels; optional environment variable `CSP105_REAL_SLS_XLSX` to run against supplied workbook. No private workbook or JSON copied into source ZIP. Actual workbook tested externally.
- `pytest -q -p no:cacheprovider tests/test_igird_slsimport105_core.py` (with optional env variable) tests 19 including 2 private-workbook cases.
- Combined scoped tests: 166 passed, 1 skipped, 10 warnings. No Streamlit/AppTest browser integration, Kaleido or full application suite run; environment lacks Streamlit, Kaleido, PyArrow and OSQP. No deployment. Engineering kernel formulas unchanged; stage load allocation/limit routing deliberately changed.
- Results generated with hypothetical geometry and applied strand forces for scoped stress verification, NOT the user's 25 m final design. Actual source forces tested; not a native GUI test.
