from copy import deepcopy
import pytest
from concrete_pmm_pro.reporting.crossbeam_loss104 import SNAPSHOT_KEY, SETTINGS, capture, prepare, signature, settings
from concrete_pmm_pro.reporting.source_digest import source_digest
from concrete_pmm_pro.reporting.native_figures99 import figure_digest
from concrete_pmm_pro.reporting.bg40_data import build_report_figure
from concrete_pmm_pro.reporting.bg40_print import prepare_print_figure
from concrete_pmm_pro.reporting.workflow_reports import build_workflow_report, universal_signature
from concrete_pmm_pro.visualization.crossbeam_loss import _anchorage_force_profile_figure
from concrete_pmm_pro.crossbeam.prestress_loss import aashto_friction_wobble_station_rows, aashto_friction_wobble_summary
from concrete_pmm_pro.crossbeam.anchorage_set import anchorage_set_end_rows, anchorage_set_station_rows, anchorage_set_summary
from concrete_pmm_pro.core.analysis import AnalysisModeSettings
from tests.test_crossbeam_analysis4c6b_station_geometry import _cip_ready_state

@pytest.fixture
def state():
    s=_cip_ready_state(); s['analysis_mode_settings']=AnalysisModeSettings(member_type='portal_frame_crossbeam')
    a=settings(s); length=s['crossbeam_ui1_length_m']
    r=aashto_friction_wobble_station_rows(s['crossbeam_ui1_tendon_profile_points'],s['crossbeam_ui1_tendon_system_rows'],length_m=length,**{k:a[k] for k in list(SETTINGS)[:4]})
    e=anchorage_set_end_rows(r,length_m=length,anchor_set_mm=a['anchorage_set_mm'],ep_mpa=a['ep_mpa'])
    t=anchorage_set_station_rows(r,e,length_m=length)
    s[SNAPSHOT_KEY]=capture(s,length_m=length,assumptions=a,friction_rows=r,station_rows=t,end_rows=e,friction_summary=aashto_friction_wobble_summary(r),anchorage_summary=anchorage_set_summary(e))
    assert s[SNAPSHOT_KEY]
    return s

def specs(s): return [f for f in build_workflow_report(s).chapters[3].figures if f.get('plot')=='native_loss_component']

def test_real_solver_records_native_parity_no_solver_on_report(state,monkeypatch):
    from concrete_pmm_pro.crossbeam import prestress_loss, anchorage_set
    def forbidden(*args,**kwargs): raise AssertionError('solver called')
    monkeypatch.setattr(prestress_loss,'aashto_friction_wobble_station_rows',forbidden)
    for k in ('anchorage_set_end_rows','anchorage_set_station_rows'): monkeypatch.setattr(anchorage_set,k,forbidden)
    before=source_digest(state); p=state[SNAPSHOT_KEY]['payload']; f=specs(state); assert len(f)==3
    for sp in f:
        fig=build_report_figure(state,sp); assert fig is not None
        expected=_anchorage_force_profile_figure(p['station_rows'],p['end_rows'],tendon_id=sp['tendon_id'],length_m=p['length_m'])
        assert figure_digest(fig)==figure_digest(expected)==figure_digest(prepare_print_figure(fig,sp,compact=True).figure)
        assert all(list(t.x)==[0.,10.,20.] for t in fig.data)
        assert [t.name for t in fig.data]==['Reference Pj','After Friction & Wobble','After Anchorage Set']
    report=build_workflow_report(state); assert report.chapters[3].status=='REVIEW'; assert 'Component force verification' in report.raw_tables
    assert len(report.raw_tables['Component force verification'])==9
    assert source_digest(state)==before

@pytest.mark.parametrize('name',list(SETTINGS))
def test_settings_change_blocks_previous_capture(state,name):
    sp=specs(state)[0]; state[SETTINGS[name]]=settings(state)[name]*1.2
    assert prepare(state)[0] is None; assert build_report_figure(state,sp) is None; assert not specs(state)

@pytest.mark.parametrize('key', ['crossbeam_ui1_tendon_profile_points','crossbeam_ui1_tendon_system_rows','crossbeam_ui1_segment_layout_rows'])
def test_model_change_invalidates(state,key):
    sp=specs(state)[0];state[key].pop(); assert build_report_figure(state,sp) is None; assert not specs(state)

@pytest.mark.parametrize('mode',['duplicate','missing','nonfinite','gate','end','force','mismatch'])
def test_invalid_records_rejected_even_with_recomputed_payload_digest(state,mode):
    record=state[SNAPSHOT_KEY];p=record['payload']; r=p['station_rows']; e=p['end_rows']
    if mode=='duplicate':r.append(deepcopy(r[0]))
    elif mode=='missing':r.pop(0)
    elif mode=='nonfinite':r[0]['P after anchorage set (kN)']=float('nan')
    elif mode=='gate':r[0]['Anchorage-set status']='REVIEW REQUIRED'
    elif mode=='end':e.pop(0)
    elif mode=='force':r[0]['P after anchorage set (kN)']=1e8
    else:r[0]['P after friction (kN)']-=10
    record['payload_signature']=source_digest(p)
    assert prepare(state)[0] is None; assert not specs(state)

def test_signature_and_tamper(state):
    sp=specs(state)[0];old=universal_signature(state); state[SNAPSHOT_KEY]['payload']['station_rows'][0]['Pj (kN)']+=1
    assert universal_signature(state)!=old; assert prepare(state)[0] is None;assert build_report_figure(state,sp) is None

def test_no_snapshot_no_chart(state):
    del state[SNAPSHOT_KEY];assert not specs(state);assert 'Open the native' in prepare(state)[1]

def test_snapshot_not_in_project_json(state):
    from concrete_pmm_pro.io.project_io import project_from_session_state, project_to_json
    assert SNAPSHOT_KEY not in project_to_json(project_from_session_state(state))


def test_project_reload_clears_session_evidence_even_for_same_model(state):
    from concrete_pmm_pro.io.project_io import project_from_session_state, apply_project_to_session_state
    model=project_from_session_state(state)
    apply_project_to_session_state(model,state)
    assert SNAPSHOT_KEY not in state
