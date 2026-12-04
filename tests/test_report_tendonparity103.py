from copy import deepcopy
import ast
from pathlib import Path
import pytest
from concrete_pmm_pro.reporting.crossbeam_tendon103 import prepare, render, source_signature
from concrete_pmm_pro.reporting.native_figures99 import figure_digest
from concrete_pmm_pro.reporting.bg40_print import prepare_print_figure
from concrete_pmm_pro.reporting.workflow_reports import build_workflow_report
from concrete_pmm_pro.reporting.bg40_data import build_report_figure
from concrete_pmm_pro.reporting.source_digest import source_digest
from concrete_pmm_pro.visualization.crossbeam_tendon import _plan_figure, _profile_figure
from tests.test_crossbeam_analysis4c6b_station_geometry import _cip_ready_state
from concrete_pmm_pro.core.analysis import AnalysisModeSettings
from concrete_pmm_pro.crossbeam.tendon_persistence import CB_PROFILE_ROWS_KEY, CB_TENDON_SYSTEM_ROWS_KEY

@pytest.fixture
def state():
    s=_cip_ready_state(); s['analysis_mode_settings']=AnalysisModeSettings(member_type='portal_frame_crossbeam'); return s

@pytest.mark.parametrize('plot,builder',[('native_tendon_plan',_plan_figure),('native_tendon_elevation',_profile_figure)])
def test_native_builder_and_report_identical_without_streamlit(state,plot,builder):
    before=source_digest(state)
    args,notes=prepare(state); assert args is not None,notes
    spec=next(s for s in build_workflow_report(state).chapters[3].figures if s['plot']==plot)
    fig=build_report_figure(state,spec)
    assert spec['native_figure'] and figure_digest(fig)==figure_digest(builder(*args))
    assert figure_digest(fig)==figure_digest(prepare_print_figure(fig,spec,compact=True).figure)
    for tendon in args[1]:
        trace=next(t for t in fig.data if t.name==tendon)
        assert list(trace.x)==[0.,10.,20.]
    assert before==source_digest(state)
    state[CB_PROFILE_ROWS_KEY][0]['dtop (mm)']+=1
    assert build_report_figure(state,spec) is None

@pytest.mark.parametrize('mutation', ['missing_coordinate','unknown_section','gap','unknown_role','incomplete_section','duplicate_station','missing_end','missing_active'])
def test_invalid_input_never_generates_replacement_chart(state,mutation):
    points=state[CB_PROFILE_ROWS_KEY]; segments=state['crossbeam_ui1_segment_layout_rows']; defs=state['crossbeam_seclib1_definitions']
    if mutation=='missing_coordinate': points[0].pop('dtop (mm)')
    elif mutation=='unknown_section': segments[0]['Section ID']='unknown'
    elif mutation=='gap': segments[1]['x_start_m']+=0.2
    elif mutation=='unknown_role': points[0]['Curve role']='invalid'
    elif mutation=='incomplete_section': defs[0]['Parameters'].pop('height_mm')
    elif mutation=='duplicate_station': points.append(deepcopy(points[0]))
    elif mutation=='missing_end': points.pop(0)
    else: state[CB_TENDON_SYSTEM_ROWS_KEY][0].pop('Active')
    before=source_digest(state)
    args,notes=prepare(state);assert args is None and notes
    spec={'plot':'native_tendon_plan','source_signature':source_signature(state)}
    assert render(state,spec) is None
    assert source_digest(state)==before

def test_both_ui_functions_import_shared_native_builder():
    root=Path(__file__).resolve().parents[1]
    tree=ast.parse((root/'concrete_pmm_pro/ui/crossbeam_pages.py').read_text())
    imports=[x for x in tree.body if isinstance(x,ast.ImportFrom) and x.module=='concrete_pmm_pro.visualization.crossbeam_tendon']
    assert len(imports)==1
    assert {'_plan_figure','_profile_figure'} <= {n.name for n in imports[0].names}
    assert not any(isinstance(n,ast.FunctionDef) and n.name in {'_plan_figure','_profile_figure'} for n in tree.body)
