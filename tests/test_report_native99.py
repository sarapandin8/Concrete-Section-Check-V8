"""Analysis figure reuse: real stored SLS/PMM results; generic beam adapter dispatch."""
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock, patch
import sys
import pandas as pd
import plotly.graph_objects as go
import pytest
from PIL import Image
from concrete_pmm_pro.reporting.bg40_data import build_report_figure
from concrete_pmm_pro.reporting.bg40_print import prepare_print_figure
from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report, build_evidence_zip
from concrete_pmm_pro.reporting.native_figures99 import figure_digest, BEAM_ROWS
from concrete_pmm_pro.reporting.workflow_reports import serviceability
from concrete_pmm_pro.visualization import sls_stress as viz
from concrete_pmm_pro.serviceability.cracking import classify_service_stress_results_for_cracking
from concrete_pmm_pro.serviceability import run_gross_section_sls_stress_check, ServiceabilitySettings
from concrete_pmm_pro.core.models import LoadCase
from tests.test_rc_pmm_solver import _sample_analysis_input
from tests.test_report_verification97 import report

@pytest.fixture
def sample():
    m=_sample_analysis_input()
    m.load_cases=[LoadCase(name='SLS QA',Pu_N=500000,Mux_Nmm=80000000,load_type='SLS'),
                  LoadCase(name='SLS other',Pu_N=600000,Mux_Nmm=10000000,load_type='SLS')]
    summary=run_gross_section_sls_stress_check(m,ServiceabilitySettings(enabled=True))
    r=report();state={'section_geometry':m.section_geometry,'serviceability_summary':summary}
    serviceability(r,state,False)
    return m,summary,r,state


def test_native_sls_figures_are_identical_to_analysis_and_preserve_summary(sample):
    m,summary,r,state=sample
    before=deepcopy(summary.model_dump())
    assert {s['plot'] for s in r.chapters[7].figures}=={'native_sls_section','native_sls_bar'}
    assert all(s['case']==summary.governing_combo and s['native_figure'] for s in r.chapters[7].figures)
    assert len(r.raw_tables['Section service stress results'])==len(summary.stress_results)
    crack=classify_service_stress_results_for_cracking(summary,summary.settings)
    data=viz.service_stress_results_to_plot_dataframe(summary,crack,summary.governing_combo)
    expected=[viz.make_sls_section_stress_figure(m.section_geometry,data,summary.governing_combo,show_labels=True),
              viz.make_sls_stress_bar_figure(data,summary.governing_combo)]
    for s,e in zip(r.chapters[7].figures,expected):
        with patch('concrete_pmm_pro.reporting.workflow_figures.stress_points',side_effect=AssertionError('legacy plot')):
            f=build_report_figure(state,s)
        assert figure_digest(f)==figure_digest(e)
        assert figure_digest(prepare_print_figure(f,s,compact=True).figure)==figure_digest(e)
    assert summary.model_dump()==before


def test_missing_case_and_geometry_do_not_generate_substitutes(sample):
    _,_,r,state=sample
    section,bar=r.chapters[7].figures
    assert build_report_figure(state,{**section,'case':'absent'}) is None
    assert build_report_figure({**state,'section_geometry':None},section) is None
    assert build_report_figure({**state,'section_geometry':None},bar) is not None
    assert build_report_figure({},bar) is None


def test_word_export_preserves_figure_digest_and_requests_double_resolution(sample):
    _,_,r,state=sample
    r.chapters=[r.chapters[7]]; r.status='FAIL'
    blob=BytesIO();Image.new('RGB',(20,10),'white').save(blob,format='PNG')
    def render(fig,**kwargs):
        assert kwargs['scale']==2
        return blob.getvalue(),[]
    with patch('concrete_pmm_pro.reporting.bg40_word.source_signature',return_value=r.signature),patch('concrete_pmm_pro.reporting.bg40_word.plotly_figure_to_png_bytes',side_effect=render):
        output=build_bg40_word_report(r,state,compact=True)
    assert len(r.figure_audit)==2
    assert all(x['status']=='EMBEDDED' and x['analysis_figure_sha256']==x['print_figure_sha256'] for x in r.figure_audit)
    assert build_evidence_zip(r,output)


@pytest.mark.parametrize('check,builder',[('Flexure','_make_beam_uls_flexure_preview_figure'),('Shear','_make_beam_uls_shear_capacity_figure'),('Torsion','_make_beam_uls_torsion_capacity_figure'),('Shear + Torsion','_make_beam_uls_combined_vt_utilization_figure')])
def test_beam_adapter_uses_analysis_builder_and_layout_only(check,builder):
    from concrete_pmm_pro.reporting.native_figures99 import beam
    import concrete_pmm_pro.ui as ui
    ap=Mock(); ap._active_beam_uls_demand_dataframe_from_session.return_value=pd.DataFrame({'Mux':[5]})
    ap._beam_uls_strength_route_from_state.return_value=SimpleNamespace(display_code_label='Test code')
    ap._beam_uls_check_input_hash.return_value='current';ap._beam_uls_is_precast_composite_bridge.return_value=False
    ap._beam_uls_combined_vt_has_finite_utilization.return_value=True
    fig=go.Figure(go.Scatter(x=[0,5],y=[1,2],name='Analysis'))
    getattr(ap,builder).return_value=fig;ap._prepare_beam_uls_static_figure.side_effect=lambda f:f
    rows=pd.DataFrame({'Case':['A'],'Status':['PASS']}); state={'analysis_mode_settings':{'member_type':'beam_girder'},'_beam_girder_uls_manual_calculation_cache':{check:{BEAM_ROWS[check]:rows,'input_hash':'current'}}}
    with patch.dict(sys.modules,{'concrete_pmm_pro.ui.analysis_page':ap}),patch.object(ui,'analysis_page',ap,create=True):
        assert beam(state,{'plot_check':check}) is fig
        getattr(ap,builder).assert_called_once(); ap._prepare_beam_uls_static_figure.assert_called_once_with(fig)
        args=getattr(ap,builder).call_args.args
        pd.testing.assert_frame_equal(args[-1],rows);assert args[-1] is not rows
        ap._beam_uls_check_input_hash.return_value='changed'
        assert beam(state,{'plot_check':check}) is None
        getattr(ap,builder).assert_called_once()


def test_pmm_native_builder_parity_from_real_stored_results():
    from concrete_pmm_pro.analysis.pmm_solver import run_rc_pmm_solver
    from concrete_pmm_pro.analysis.capacity_check import check_uls_demands_against_rc_pmm
    from concrete_pmm_pro.analysis.result_models import pmm_result_to_display_dataframe
    from concrete_pmm_pro.visualization import pmm_dashboard as p
    from concrete_pmm_pro.reporting.native_figures99 import pmm
    m=_sample_analysis_input();result=run_rc_pmm_solver(m);dc=check_uls_demands_against_rc_pmm(result,m.load_cases)
    active=p.get_active_uls_load_cases(m.load_cases);case=dc.governing_combo;selected=p.get_selected_load_case(active,case)
    assert selected is not None
    state={'rc_pmm_result':result,'rc_demand_capacity_result':dc,'load_cases':m.load_cases}
    expected=p.make_pmm_3d_dashboard_figure(pmm_result_to_display_dataframe(result),p.demand_load_cases_to_display_dataframe(active),selected,dc)
    assert figure_digest(pmm(state,{'case':case}))==figure_digest(expected)
    assert pmm(state,{'case':'missing'}) is None
