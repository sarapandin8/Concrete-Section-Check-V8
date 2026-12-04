"""Real calculated CIP inputs; isolated dispatch tests, not Streamlit rendering."""
from unittest.mock import Mock, patch
from copy import deepcopy
import sys
import pandas as pd
import plotly.graph_objects as go
import pytest
from concrete_pmm_pro.reporting.workflow_reports import build_workflow_report, CB_RESULTS
from concrete_pmm_pro.reporting.bg40_data import build_report_figure
from concrete_pmm_pro.reporting.bg40_print import prepare_print_figure
from concrete_pmm_pro.reporting.native_figures99 import figure_digest
from qa.report_chartparity100_fixture import calculated_cip

@pytest.fixture(scope='module')
def calculated():
    state = calculated_cip(); report = build_workflow_report(state)
    return state, report


def specs(report):
    return [s for c in report.chapters for s in c.figures if s.get('plot') == 'crossbeam']


def test_full_cip_report_has_all_eight_current_check_results(calculated):
    state, report = calculated
    assert len(report.chapters) == 10
    assert set(report.controls.Check) == set(CB_RESULTS)-{'Deflection'}
    assert not report.controls.Status.eq('STALE').any()
    assert all(s['native_figure'] for s in specs(report))
    uls = [s for s in specs(report) if s['plot_check'] in ('Flexure','Shear','Torsion','Shear + Torsion')]
    assert len(uls) == 6 and all('case' not in s for s in uls)

@pytest.mark.parametrize('check,builder', [
    ('Flexure','_make_crossbeam_uls_flexure_figure'),('Shear','_make_crossbeam_uls_shear_figure'),
    ('Torsion','_make_crossbeam_uls_torsion_figure'),('Shear + Torsion','_make_crossbeam_uls_combined_vt_component_figure'),
    ('At Transfer','_make_crossbeam_transfer_stress_figure'),('At Final Service','_make_crossbeam_transfer_stress_figure'),
    ('Transfer deflection','_make_crossbeam_sls_deflection_figure'),('Service deflection','_make_crossbeam_sls_deflection_figure')])
def test_native_dispatch_with_real_stored_result(calculated,check,builder):
    import concrete_pmm_pro.ui as ui
    state,report = calculated
    spec = next(s for s in specs(report) if s['plot_check']==check)
    fig = go.Figure(go.Scatter(x=[0, 20], y=[1, 2],name='QA dispatch sentinel')).update_xaxes(range=[-1,21])
    ap = Mock(); ap._beam_uls_float.side_effect=lambda x: float(x or 0.)
    ap._crossbeam_uls_demand_dataframe.return_value = pd.DataFrame({'Station x (m)':[0.,20.]})
    ap._crossbeam_shear_demand_plot_rows.side_effect=lambda x: x
    getattr(ap,builder).return_value=fig;ap._prepare_beam_uls_static_figure.side_effect=lambda x:x
    before=figure_digest(fig)
    with patch.dict(sys.modules,{'concrete_pmm_pro.ui.analysis_page':ap}),patch.object(ui,'analysis_page',ap,create=True):
        assert build_report_figure(state,spec) is fig
        getattr(ap,builder).assert_called_once(); ap._prepare_beam_uls_static_figure.assert_called_once_with(fig)
        args, kwargs = getattr(ap,builder).call_args
        if check=='Shear':
            source=pd.DataFrame(state[CB_RESULTS[check]]['rows'])
            pd.testing.assert_frame_equal(args[1],source)
            pd.testing.assert_frame_equal(args[2],source.loc[source['Location type'].eq('PHYSICAL SEGMENT JOINT')])
            pd.testing.assert_frame_equal(args[3],source.loc[source['Location type'].isin(['COLUMN FACE','ACI h/2 CRITICAL SECTION'])])
            assert not args[3].empty
        if check=='At Final Service':
            assert kwargs['compression_column']=="0.60f'c reference MPa"
            assert kwargs['tension_column']=='Class U threshold MPa'
            assert kwargs['upper_class_threshold_column']=='Class C threshold MPa'
            assert kwargs['joint_transfer_no_tension'] is False
        if check=='At Transfer': assert 'compression_column' not in kwargs
        if check=='Flexure':
            assert args[0] is ap._crossbeam_uls_demand_dataframe.return_value
        assert figure_digest(prepare_print_figure(fig,spec,compact=True).figure)==before
        stale=deepcopy(state)
        result=stale[spec['source_key']]
        result['input_fingerprint']='invalid';result['fingerprint']='invalid'
        assert build_report_figure(stale,spec) is None
        getattr(ap,builder).assert_called_once()


def test_segmental_two_cases_retain_all_joint_and_support_rows():
    from tests.test_crossbeam_analysis2_uls_shear import _ready_state
    from concrete_pmm_pro.analysis.crossbeam_uls_shear import build_crossbeam_uls_shear_preparation, run_crossbeam_uls_shear
    from concrete_pmm_pro.core.analysis import AnalysisModeSettings
    from concrete_pmm_pro.state.dirty_state import mark_analysis_current
    import concrete_pmm_pro.ui as ui
    state = _ready_state()
    state['analysis_mode_settings'] = AnalysisModeSettings(member_type='portal_frame_crossbeam')
    loads = state['crossbeam_uls_loads_table']
    state['crossbeam_uls_loads_table'] = loads + [{**row, 'Case Name':'ULS-02', 'V2':row['V2']*.75} for row in loads]
    prep = build_crossbeam_uls_shear_preparation(state)
    assert prep.ready, prep.errors
    state[CB_RESULTS['Shear']] = run_crossbeam_uls_shear(prep)
    mark_analysis_current(state, workspace='QA')
    report = build_workflow_report(state)
    shear_specs = [s for s in specs(report) if s['plot_check']=='Shear']
    assert len(shear_specs)==1 and 'case' not in shear_specs[0]
    fig = go.Figure(go.Scatter(x=[0,20], y=[1,2]))
    ap = Mock();ap._beam_uls_float.side_effect=lambda x:float(x or 0.)
    ap._crossbeam_shear_demand_plot_rows.side_effect=lambda x:x
    ap._make_crossbeam_uls_shear_figure.return_value=fig;ap._prepare_beam_uls_static_figure.side_effect=lambda f:f
    before=deepcopy(state[CB_RESULTS['Shear']])
    with patch.dict(sys.modules, {'concrete_pmm_pro.ui.analysis_page':ap}),patch.object(ui,'analysis_page',ap,create=True),patch('concrete_pmm_pro.analysis.crossbeam_uls_shear.run_crossbeam_uls_shear',side_effect=AssertionError('No report-time solve')):
        assert build_report_figure(state,shear_specs[0]) is fig
    args,kw=ap._make_crossbeam_uls_shear_figure.call_args
    assert set(args[1].Case)=={'ULS-01','ULS-02'}
    assert set(args[2].Case)=={'ULS-01','ULS-02'}
    assert set(args[3].Case)=={'ULS-01','ULS-02'}
    assert set(args[2]['Location type'])=={'PHYSICAL SEGMENT JOINT'}
    from concrete_pmm_pro.reporting.source_digest import source_digest
    assert source_digest(before)==source_digest(state[CB_RESULTS['Shear']])
