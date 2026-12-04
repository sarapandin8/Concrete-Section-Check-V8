from copy import deepcopy
from io import BytesIO
import json
from unittest.mock import patch
from zipfile import ZipFile
import pandas as pd
from docx import Document
from concrete_pmm_pro.reporting.section_stress_compact102 import stress_views, stress_method_groups, MAIN
from concrete_pmm_pro.reporting.bg40_data import Calculation
from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report, build_evidence_zip
from tests.test_report_native99 import sample


def test_lossless_views_with_duplicate_points_and_zero_limit_failure():
    d=pd.DataFrame([dict(zip(MAIN,['S1','Top',1.25,0,None,'FAIL'])),dict(zip(MAIN,['S1','Top',-1.25,15.75,.079,'PASS']))],index=[7,7])
    d['Eligible']=[True,False]; d['External (MPa)']=[1.25,-1.25]; d['Note']=['zero tension limit','secondary point']
    before=d.copy(deep=True)
    main,detail=stress_views(d)
    assert len(main)==len(detail)==2 and len(main.columns)==7
    assert main['Report row'].tolist()==[1,2] and main.Status.tolist()==['FAIL','PASS']
    assert pd.isna(main.Utilization.iloc[0]) and main['Limit (MPa)'].iloc[0]==0
    pd.testing.assert_frame_equal(main.merge(detail,on='Report row')[d.columns],d.reset_index(drop=True))
    pd.testing.assert_frame_equal(d,before)
    assert stress_views(d.drop(columns='Status')) is None
    assert stress_views(d.assign(**{'Report row':[3,4]})) is None


def test_method_groups_preserve_every_original_calculation_and_reference():
    f='σtotal = σexternal + σprestress'
    values=[Calculation('S1 | Top',f,'first','FAIL','Code A'),Calculation('S1 | Top',f,'second','PASS','Code A'),Calculation('S2 | Top',f,'third','PASS','Code B')]
    result=stress_method_groups(values,{})
    assert len(result)==2
    restored={i:Calculation(title,formula,sub,result,ref) for (formula,ref),rows in result for i,title,sub,result in rows}
    assert list(restored.values())==values
    assert stress_method_groups(values,{'worksheet':object()}) is None
    assert stress_method_groups([*values,Calculation('x','unknown','a','b','c')],{}) is None


def export(r,state,**kw):
    with patch('concrete_pmm_pro.reporting.bg40_word.source_signature',return_value=r.signature):
        return build_bg40_word_report(r,state,include_figures=False,**kw)


def test_real_solver_compact_word_has_complete_stress_rows_and_evidence(sample):
    _,summary,r,state=sample
    r.chapters=[r.chapters[7]]
    source=r.chapters[0].tables[0].data.copy(deep=True)
    old=deepcopy(summary.model_dump()); old_calcs=deepcopy(r.chapters[0].calculations)
    blob=export(r,state,compact=True); doc=Document(BytesIO(blob))
    table=next(t for t in doc.tables if [c.text for c in t.rows[0].cells]==['Report row',*MAIN])
    assert len(table.rows)==len(source)+1
    assert [row.cells[-1].text for row in table.rows[1:]]==list(source.Status)
    assert [row.cells[0].text for row in table.rows[1:]]==[str(i) for i in range(1,len(source)+1)]
    assert sum(p.text.startswith('Method 8.') for p in doc.paragraphs)==len(set((c.formula,c.reference) for c in old_calcs))
    trace_tables=[t for t in doc.tables if [c.text for c in t.rows[0].cells]==['Trace','Case / Point','Substituted values','Stored result']]
    assert sum(len(t.rows)-1 for t in trace_tables)==len(old_calcs)
    assert 'Appendix C Worksheet Supporting Records' in '\n'.join(p.text for p in doc.paragraphs)
    pd.testing.assert_frame_equal(r.chapters[0].tables[0].data,source)
    assert r.chapters[0].calculations==old_calcs and summary.model_dump()==old
    with ZipFile(BytesIO(build_evidence_zip(r,blob))) as z:
        assert len(json.loads(z.read('Calculations.json'))[0]['calculations'])==len(old_calcs)
        assert z.read('Calculation_Report_BG40.docx')==blob


def test_no_appendices_keeps_original_full_report(sample):
    _,_,r,state=sample; r.chapters=[r.chapters[7]]
    doc=Document(BytesIO(export(r,state,compact=True,include_appendices=False)))
    assert not any(p.text.startswith('Method 8.') for p in doc.paragraphs)
    assert not any(p.text.startswith('Appendix C') for p in doc.paragraphs)
    assert any('External (MPa)' in [c.text for c in t.rows[0].cells] for t in doc.tables)
