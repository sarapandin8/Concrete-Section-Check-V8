"""Report-only regressions: no solver or UI runtime is required."""
from io import BytesIO
from collections import Counter
from copy import deepcopy
from unittest.mock import patch
import pandas as pd
import plotly.graph_objects as go
from docx import Document
from docx.oxml.ns import qn
from concrete_pmm_pro.reporting.bg40_word import _table, build_bg40_word_report
from concrete_pmm_pro.reporting.bg40_data import Chapter, Calculation, CalculationReport
from concrete_pmm_pro.reporting.bg40_print import prepare_print_figure
from concrete_pmm_pro.reporting.report_models import ReportMetadata
from concrete_pmm_pro.reporting.report_text import parameter_fields
from concrete_pmm_pro.reporting.bg40_template import document, heading
from concrete_pmm_pro.reporting.word_stream import StreamingWordBody


def fixture_report():
    chapter = Chapter(7, 'ULS Shear and Torsion Design', status='REVIEW')
    data = pd.DataFrame({'Case':['ULS A']*3, 'Station x (m)':[0.,5.,5.],
        'Stage':['Final']*3, 'StepType':['Max','Max','Min'], 'Vu':[120.,220.,-180.],
        'Mu':[0.,500.,-410.], 'Tu':[10.,15.,-12.], 'Capacity':[300.,300.,280.],
        'D/C':[.4,.733,.643], 'Status':['PASS','PASS','REVIEW']})
    chapter.table('Stored source rows',data,'Hypothetical report QA fixture')
    chapter.table('Shear along span for QA',data,'Hypothetical report QA fixture')
    long_ref='AASHTO LRFD 5.7.3.3; Detailed source note for the shear calculation remains applicable.'
    chapter.calculations.extend([
        Calculation('Shear | ULS A | x=5 m | Shear resistance', 'Vn = Vc + Vs', 'Vn = 120 + 180', 'Vn = 300 kN', long_ref),
        Calculation('Shear | ULS A | x=5 m | Resistance ratio', 'D/C = 220 / 300', 'D/C = 0.733', '0.733', 'Stored QA illustration'),
        Calculation('Torsion | ULS A | x=5 m | Torsion ratio', 'D/C = 12 / 30', 'D/C = 0.400', '0.400', long_ref),
    ])
    chapter.figures.append({'kind':'uls','title':'Stored shear chart'})
    report=CalculationReport(ReportMetadata(report_title='REPORT LAYOUT QA',project_name='Hypothetical source rows',revision='QA',note='Layout test only; not a project design calculation.'),
        'AASHTO LRFD 9th Edition',[chapter],pd.DataFrame(),pd.DataFrame(), 'qa-only','REVIEW',[],workflow_key='crossbeam',workflow_label='Portal Frame Crossbeam')
    return report, data


def test_wide_tables_preserve_duplicate_station_rows_and_values_in_all_panels():
    _, data=fixture_report(); before=data.copy(deep=True)
    doc=document()
    with StreamingWordBody(doc) as stream:
        _table(doc,data,'Source data','QA source')
        out=stream.save()
    result=Document(BytesIO(out)); seen={}
    for table in result.tables:
        headers=[c.text for c in table.rows[0].cells]
        assert {'Report row','Case','Station x (m)'}.issubset(headers)
        assert len(headers)<=7
        assert table.rows[0]._tr.xpath('./w:trPr/w:tblHeader')
        assert table.rows[0]._tr.xpath('./w:trPr/w:cantSplit')
        for row in table.rows[1:]:
            cells=dict(zip(headers,(c.text for c in row.cells)))
            rowid=int(cells.pop('Report row'))
            seen.setdefault(rowid,{}).update(cells)
    assert set(seen)=={1,2,3}
    for i,record in seen.items():
        for col,val in data.iloc[i-1].items():
            assert record[col]==(f'{val:,.6g}' if isinstance(val,float) else str(val))
    pd.testing.assert_frame_equal(data,before)


def test_complete_numbered_notes_and_no_figures_preserve_span_table():
    report,data=fixture_report(); before=deepcopy(report.chapters[0].calculations)
    with patch('concrete_pmm_pro.reporting.bg40_word.source_signature',return_value='qa-only'):
        blob=build_bg40_word_report(report,{},include_figures=False,compact=True)
    doc=Document(BytesIO(blob))
    body='\n'.join(doc.element.body.itertext())
    paras=[p.text for p in doc.paragraphs]
    assert any('Shear along span for QA' in p for p in paras)
    for key in ('C7.1-01*','C7.2-01*'):
        assert any(p.startswith(key) for p in paras)
        assert any(key in c.text for t in doc.tables for row in t.rows for c in row.cells)
    assert report.chapters[0].calculations==before
    assert report.figure_audit==[]
    assert doc.element.xpath('.//m:oMath')
    assert all(p.paragraph_format.keep_with_next for p in doc.paragraphs if p.text.startswith(('Chapter 7 ULS','C7.1  ','C7.2  ')))


def test_uls_print_uses_actual_stored_control_station_without_fabricated_force():
    fig=go.Figure([go.Scatter(x=[0,5,5,10],y=[0,100,120,0],name='Vu demand'),go.Scatter(x=[5],y=[100],mode='markers',name='Gov. shear')])
    fig.update_layout(meta={'igird_report_selected_control':{'Station':'10.000 m','Component':'Minimum Av/s','Basis':'D/C','D/C or ratio':'0.450'}})
    before=fig.to_json()
    presentation=prepare_print_figure(fig,{'kind':'uls'},compact=True)
    assert fig.to_json()==before
    assert list(presentation.figure.data[0].x)==[0,5,5,10]
    assert list(presentation.figure.data[0].y)==[0,100,120,0]
    assert presentation.figure.data[1].visible is False
    line=next(s for s in presentation.figure.layout.shapes if s.name=='stored-control-station')
    assert line.x0==line.x1==10 and line.yref=='paper'
    assert 'Minimum Av/s; D/C 0.450' in presentation.caption


def test_known_parameter_labels_and_unknown_keys_are_preserved():
    assert parameter_fields('span_length_m','35')==('Span length','35','m')
    assert parameter_fields('fci mpa','40')==('Concrete strength at transfer','40','MPa')
    assert parameter_fields('unfamiliar calibration','0.5')==('unfamiliar calibration','0.5','')


def test_all_heading_levels_have_pagination_guards():
    doc=document()
    for level in (1,2,3):
        p=heading(doc,'QA heading',level)
        assert p.paragraph_format.keep_with_next
        assert p.paragraph_format.keep_together
        assert p.paragraph_format.widow_control
