"""Report-only verification plus a native integration test for the pinned runtime."""
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, patch
from zipfile import ZipFile
import json
import pandas as pd
import pytest
from docx import Document

from concrete_pmm_pro.reporting.bg40_data import CalculationReport, Chapter
from concrete_pmm_pro.reporting.report_models import ReportMetadata
from concrete_pmm_pro.reporting.verification_controls import beam_decision, stored_service_control, scaled_value
from concrete_pmm_pro.reporting.workflow_reports import control, equations, serviceability
from concrete_pmm_pro.reporting.compact_report import compact_rows
from concrete_pmm_pro.reporting.workflow_figures import beam
from concrete_pmm_pro.reporting.bg40_print import prepare_print_figure
from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report, build_evidence_zip


def report():
    return CalculationReport(ReportMetadata(project_name='Hypothetical QA; not project design'), 'AASHTO LRFD 9th Edition',
        [Chapter(n,f'QA Chapter {n}') for n in range(1,11)], pd.DataFrame(),pd.DataFrame(),'qa','REVIEW',[],workflow_key='bridge_beam')


def source():
    return pd.DataFrame([{'Case':'U1','Governing x':'2.000 m','Source ItemType':'Max','Source row set':1,
        'Status':'FAIL','Abs demand kN':100.,'φVn kN':200.,'Strength D/C value':.5,'Detailing D/C value':1.8,'Governing D/C value':1.8},
        {'Case':'U1','Governing x':'8.000 m','Source ItemType':'Min','Source row set':2,
        'Status':'PASS','Abs demand kN':180.,'φVn kN':200.,'Strength D/C value':.9,'Detailing D/C value':.7,'Governing D/C value':.9}], index=[7,7])


def test_adapter_uses_analysis_selected_row_and_status_not_an_independent_ranking():
    data=source(); before=data.copy(deep=True)
    # Deliberately select a different row than largest ratio to verify routing.
    ap=SimpleNamespace(_beam_uls_shear_decision_summary=Mock(return_value={'row':data.iloc[1].to_dict(),'status':'REVIEW','reason':'native basis'}),
        _beam_uls_shear_utilization_display=Mock(return_value='Strength 0.900; Detailing 0.700'))
    row,status,reason,util=beam_decision(ap,'Shear',data,{})
    assert row==data.iloc[1].to_dict() and status=='REVIEW' and reason=='native basis'
    assert util=='Strength 0.900; Detailing 0.700'
    assert list(ap._beam_uls_shear_decision_summary.call_args.args[0].index)==[0,1]
    pd.testing.assert_frame_equal(data,before)
    r=report(); control(r,'Shear',status,row,'shear_check_df',r.code,decision_reason=reason,analysis_utilization=util)
    assert r.controls.iloc[0]['Source ItemType']=='Min'
    assert r.controls.iloc[0]['Stored row status']=='PASS' and r.controls.iloc[0].Status=='REVIEW'
    assert r.controls.iloc[0]['D/C']==.9


@pytest.mark.parametrize('block,review,present,expected',[(True,False,True,'SOURCE BLOCKED'),(False,True,True,'REVIEW — SOURCE'),(False,False,False,'REVIEW — SOURCE'),(False,False,True,'PASS')])
def test_interaction_never_overrides_source_gate(block,review,present,expected):
    data=source().iloc[[1]].copy(); ap=SimpleNamespace(
        _beam_uls_governing_flexure_preview_row=Mock(),_beam_uls_governing_torsion_row=Mock(),
        _beam_uls_governing_combined_vt_row=Mock(return_value=data.iloc[0].to_dict()),
        _beam_uls_combined_vt_source_strength_gate=Mock(return_value={'has_blocker':block,'has_review':review,'detail':'native gate'}))
    frames={'Shear':data,'Torsion':data} if present else {'Shear':data}
    row,status,reason,_=beam_decision(ap,'Shear + Torsion',data,frames)
    assert status==expected and row['Status']=='PASS' and reason=='native gate'
    assert ap._beam_uls_combined_vt_source_strength_gate.call_args.args[1] is frames.get('Torsion')


def test_service_control_does_not_attach_max_ratio_to_wrong_point():
    rows=pd.DataFrame([{'combo_name':'S1','point_name':'A','status':'FAIL','utilization':None,'include_in_governing':True},
        {'combo_name':'S1','point_name':'B','status':'PASS','utilization':.7,'include_in_governing':True},
        {'combo_name':'S1','point_name':'A','status':'PASS','utilization':.2,'include_in_governing':False}])
    summary={'governing_combo':'S1','governing_point':'A','max_utilization':.7}
    row,reason=stored_service_control(summary,rows)
    assert not reason and row['status']=='FAIL' and pd.isna(row['utilization'])
    row,reason=stored_service_control(summary,pd.concat([rows,rows.iloc[[0]]]))
    assert 'ambiguous' in reason and 'utilization' not in row
    assert scaled_value(None,1e3) is None and scaled_value(0,1e3)==0


def test_actual_service_solver_handoff_matches_stored_governing_case_and_point():
    from tests.test_rc_pmm_solver import _sample_analysis_input
    from concrete_pmm_pro.core.models import LoadCase
    from concrete_pmm_pro.serviceability import run_gross_section_sls_stress_check,ServiceabilitySettings
    model=_sample_analysis_input(); model.load_cases=[LoadCase(name='SLS QA',Pu_N=500000,Mux_Nmm=80000000,load_type='SLS')]
    summary=run_gross_section_sls_stress_check(model,ServiceabilitySettings(enabled=True))
    before=deepcopy(summary.model_dump()); r=report()
    serviceability(r,{'serviceability_summary':summary},False)
    assert r.controls.iloc[0].Case==summary.governing_combo
    assert r.controls.iloc[0]['Station / Point']==summary.governing_point
    point=next(x for x in summary.stress_results if x.combo_name==summary.governing_combo and x.point_name==summary.governing_point)
    assert r.controls.iloc[0]['D/C']==pytest.approx(point.utilization)
    assert summary.model_dump()==before


def test_repeated_worksheet_contexts_keep_both_source_records_and_word_evidence():
    r=report(); c=r.chapters[6]
    first,second=source().to_dict('records'); second['Governing x']=first['Governing x']
    for row in (first,second): equations(c,row,'Shear | U1',r.code)
    assert len(c.worksheets)==2 and len(c.calculations)==2
    assert list(c.worksheets)[1].endswith('Record 2')
    with patch('concrete_pmm_pro.reporting.bg40_word.source_signature',return_value='qa'):
        blob=build_bg40_word_report(r,{},include_figures=False,compact=True)
    doc=Document(BytesIO(blob)); assert doc.element.xpath('.//m:oMath')
    evidence=build_evidence_zip(r,blob)
    with ZipFile(BytesIO(evidence)) as z:
        records=json.loads(z.read('Worksheets.json'))[6]['worksheets']; assert len(records)==2
        assert z.read('Calculation_Report_BG40.docx')==blob


def test_compact_retains_each_source_bound_even_if_small():
    data=pd.DataFrame([{'Case':'ULS','Status':'PASS','Source ItemType':b,'Source row set':s,'Station x (m)':x,'D/C value':base+x/1000}
        for b,s,base in [('Max',1,.9),('Min',1,.1),('Min',2,.2)] for x in range(15)])
    compact,note=compact_rows(data)
    assert len(compact)==6 and '6/45' in note
    assert set(zip(compact['Source ItemType'],compact['Source row set']))=={('Max',1),('Min',1),('Min',2)}


def test_print_reference_line_matches_control_without_changing_values():
    data=source().reset_index(drop=True)
    spec={'kind':'workflow82','plot':'beam','plot_check':'Shear','title':'Shear QA',
        'analysis_control':{'Station':'2.000 m','Case':'U1','Status':'FAIL','Source ItemType':'Max'}}
    chart=beam(data,spec); before=chart.to_json(); printed=prepare_print_figure(chart,spec)
    shape=next(s for s in printed.figure.layout.shapes if s.name=='analysis-control-station')
    assert shape.x0==shape.x1==2 and shape.yref=='paper'
    assert 'Source ItemType: Max' in printed.caption and chart.to_json()==before


def test_native_analysis_shear_decision_on_duplicate_index():
    pytest.importorskip('streamlit'); pytest.importorskip('pyarrow')
    from concrete_pmm_pro.ui import analysis_page as ap
    data=source(); expected=ap._beam_uls_shear_decision_summary(data.reset_index(drop=True))
    row,status,_,_=beam_decision(ap,'Shear',data,{})
    assert row==expected['row'] and status==expected['status']


def test_beam_report_adapter_excludes_stale_source_before_combined_gate():
    """Run the report assembly with a controlled read-only UI adapter double."""
    from concrete_pmm_pro import ui
    from concrete_pmm_pro.reporting.workflow_reports import beam as collect
    data=source().reset_index(drop=True)
    a=data.iloc[0].to_dict(); b=data.iloc[1].to_dict()
    ap=SimpleNamespace(_beam_uls_shear_decision_summary=Mock(return_value={'row':a,'status':'FAIL','reason':'native decision'}),
        _beam_uls_shear_utilization_display=Mock(return_value='Strength 0.500; Detailing 1.800'),
        _beam_uls_governing_flexure_preview_row=Mock(),_beam_uls_governing_torsion_row=Mock(),
        _beam_uls_governing_combined_vt_row=Mock(return_value=b),
        _beam_uls_combined_vt_source_strength_gate=Mock(return_value={'has_blocker':True,'has_review':False,'detail':'native gate'}),
        _active_beam_uls_demand_dataframe_from_session=Mock(return_value=pd.DataFrame()),
        _beam_uls_strength_route_from_state=Mock(return_value='route'),_beam_uls_check_input_hash=Mock(return_value='current'))
    state={'_beam_girder_uls_manual_calculation_cache':{
        'Shear':{'shear_check_df':data},'Torsion':{'input_hash':'old','torsion_check_df':data},
        'Shear + Torsion':{'combined_vt_df':data.iloc[[1]].assign(**{'Overall D/C value':.9})}}}
    r=report()
    with patch.object(ui,'analysis_page',ap,create=True): collect(r,state,False)
    rows=r.controls.set_index('Check')
    assert rows.loc['Flexure','Status']=='NOT CALCULATED'
    assert rows.loc['Torsion','Status']=='STALE'
    assert rows.loc['Shear + Torsion','Status']=='SOURCE BLOCKED'
    assert rows.loc['Shear + Torsion','Stored row status']=='PASS'
    assert ap._beam_uls_combined_vt_source_strength_gate.call_args.args[1] is None
    assert 'Torsion full station results' not in r.raw_tables
    assert r.chapters[6].figures[0]['analysis_control']['Station']=='2.000 m'
    pd.testing.assert_frame_equal(state['_beam_girder_uls_manual_calculation_cache']['Shear']['shear_check_df'],data)


def test_absolute_value_uses_native_word_delimiters():
    from concrete_pmm_pro.reporting.worksheet_word import math_content
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    node=OxmlElement('m:oMath'); math_content(node,'D/C = |Vu| / φVn')
    delim=node.find(qn('m:d')); assert delim is not None
    assert delim.find(qn('m:dPr')).find(qn('m:begChr')).get(qn('m:val'))=='|'
    assert delim.find(qn('m:dPr')).find(qn('m:endChr')).get(qn('m:val'))=='|'
    assert list(delim.iter(qn('m:sSub')))
