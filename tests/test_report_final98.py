"""Report-only release gates: completeness and evidence binding."""
from io import BytesIO
from copy import deepcopy
from zipfile import ZipFile
from unittest.mock import patch
import hashlib
import json
import pandas as pd
import pytest
import plotly.graph_objects as go
from PIL import Image
from docx import Document
from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report, build_evidence_zip, _governing_tables
from concrete_pmm_pro.reporting.bg40_data import VERSION
from concrete_pmm_pro.reporting.export_runtime import environment_snapshot, RELEASE
from tests.test_report_recovery95 import fixture_report


def test_summary_keeps_all_decisions_and_source_fields():
    data=pd.DataFrame([{'Check':'Shear','Case':'ULS A','Status':'FAIL','Station / Point':i,
        'D/C':.5+i/100,'Stored row status':'FAIL','Source':'file A','Decision basis':f'Gate {i}'} for i in range(20)],index=[3]*20)
    main,detail=_governing_tables(data)
    assert len(main)==len(detail)==20 and len(main.columns)<=7
    assert main['Report row'].tolist()==list(range(1,21))
    recombined=main.merge(detail,on='Report row').drop(columns='Report row')[data.columns]
    pd.testing.assert_frame_equal(recombined,data.reset_index(drop=True))
    report,_=fixture_report(); report.controls=data
    with patch('concrete_pmm_pro.reporting.bg40_word.source_signature',return_value=report.signature):
        blob=build_bg40_word_report(report,{},include_figures=False,compact=True)
    doc=Document(BytesIO(blob)); assert any(len(t.rows)==21 and 'D/C' in [c.text for c in t.rows[0].cells] for t in doc.tables)
    assert 'Gate 19' in '\n'.join(c.text for t in doc.tables for r in t.rows for c in r.cells)


def test_no_appendices_no_table_row_reduction():
    report,_=fixture_report(); data=pd.DataFrame({'Case':['ULS']*20,'Station x (m)':range(20),'D/C':[.2]*20,'Status':['PASS']*20})
    report.chapters[0].table('Complete QA rows',data,'source')
    with patch('concrete_pmm_pro.reporting.bg40_word.source_signature',return_value=report.signature):
        blob=build_bg40_word_report(report,{},include_figures=False,include_appendices=False,compact=True)
    doc=Document(BytesIO(blob)); assert any(len(t.rows)==21 and 'Station x (m)' in [c.text for c in t.rows[0].cells] for t in doc.tables)


def with_figures():
    report,_=fixture_report(); report.chapters[0].figures=[{'kind':'uls','title':f'QA chart {i}'} for i in (1,2)]
    images=[]
    for color in ('red','blue'):
        out=BytesIO(); Image.new('RGB',(12,10),color).save(out,format='PNG'); images.append(out.getvalue())
    with patch('concrete_pmm_pro.reporting.bg40_word.source_signature',return_value=report.signature),patch('concrete_pmm_pro.reporting.bg40_word.build_report_figure',return_value=go.Figure(go.Scatter(x=[0,1],y=[0,1]))),patch('concrete_pmm_pro.reporting.bg40_word.plotly_figure_to_png_bytes',side_effect=[(im,[]) for im in images]):
        blob=build_bg40_word_report(report,{},compact=True)
    return report,blob,images


def test_evidence_matches_document_identity_and_exact_image_hashes():
    report,blob,images=with_figures()
    doc=Document(BytesIO(blob)); assert doc.core_properties.identifier==f'CSP:{VERSION}:{report.signature}'
    with ZipFile(BytesIO(build_evidence_zip(report,blob))) as z:
        assert json.loads(z.read('Provenance.json'))['word_sha256']==hashlib.sha256(blob).hexdigest()
        for i,im in enumerate(images,1):
            assert z.read(f'figures/Figure_7_{i}.png')==im
            assert report.figure_audit[i-1]['image_sha256']==hashlib.sha256(im).hexdigest()


@pytest.mark.parametrize('fault,error',[('signature','source signature'),('order','figure identity'),('hash','SHA256')])
def test_evidence_rejects_mismatched_source_or_figure(fault,error):
    report,blob,_=with_figures()
    if fault=='signature': report.signature='different'
    if fault=='order': report.figure_audit.reverse()
    if fault=='hash': report.figure_audit[0]['image_sha256']='0'*64
    with pytest.raises(ValueError,match=error): build_evidence_zip(report,blob)


def test_diagnostics_identify_missing_runtime_without_throwing():
    from importlib.metadata import PackageNotFoundError
    with patch('concrete_pmm_pro.reporting.export_runtime.version',side_effect=PackageNotFoundError('missing')):
        result=environment_snapshot()
    assert result['release']==RELEASE==VERSION
    assert all(result[name]=='NOT INSTALLED' for name in ('streamlit','kaleido','pyarrow'))
