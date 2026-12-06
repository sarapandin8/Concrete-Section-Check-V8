from copy import deepcopy
import os,json
from pathlib import Path
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import igird_modelsync109 as sync
from concrete_pmm_pro.analysis.igird_flexure_development import development_settings as flex
from concrete_pmm_pro.analysis.igird_combined_vt import development_settings as vt
from concrete_pmm_pro.io.project_io import project_from_json,apply_project_to_session_state,project_from_session_state
from concrete_pmm_pro.ui import section_builder as sb,analysis_page as ap
from test_igird_autosync107 import legacy


def example():
    s=legacy();s['section_parameters_preset_key']='parametric_i_girder'; p=s['section_parameters']
    p['deck_long_rebar_credit_positive_mn']=True
    for face in ('top','bottom'):
        k='deck_long_rebar_'+face+'_';p.update({k+'diameter_mm':16,k+'spacing_mm':150,k+'start_m':0.,k+'end_m':20.,k+'continuous_confirmed':True,k+'left_anchored':True,k+'right_anchored':True})
    s[sync.SHEAR]=pd.DataFrame([{'Zone':name,'Active':True,'x_start_m':a,'x_end_m':b,'Spacing_mm':v} for name,a,b,v in zip(sync.ZONES,[0,1.5,6,14,18.5],[1.5,6,14,18.5,20],[70,100,200,100,70])])
    s[sync.FLEX]={a:False for a,b in sync.PAIRS}|{'bar_ld_mm':600.}
    s[sync.VT]={b:True for a,b in sync.PAIRS}|{'development_length_mm':700.}
    return s

@pytest.mark.parametrize('new',[25.,15.])
def test_resize_full_span_confirmed_only(new):
    s=example();p=deepcopy(s['section_parameters']);out,faces=sync.resize_deck(p,20,new)
    assert faces==['top','bottom'];assert p==s['section_parameters']
    for face in faces:
        k='deck_long_rebar_'+face+'_';assert out[k+'end_m']==new;assert out[k+'spacing_mm']==150
        assert not any(out[k+x] for x in ('continuous_confirmed','left_anchored','right_anchored'))

@pytest.mark.parametrize('override',[{'deck_long_rebar_top_start_m':.3},{'deck_long_rebar_top_end_m':19.8},{'deck_long_rebar_top_continuous_confirmed':False}])
def test_custom_deck_cutoffs_preserved(override):
    s=example();p=s['section_parameters'];p.update(override);out,faces=sync.resize_deck(p,20,25)
    assert faces==['bottom'];assert all(out[k]==v for k,v in p.items() if k.startswith('deck_long_rebar_top_'))

def test_span_edit_real_integration_resets_evidence_no_source_changes(monkeypatch):
    s=example();s['parametric_i_girder_deck_long_rebar_top_end_m']=20.;s['igird_modelsync109_decl_bars_continuous_confirmed']=True
    s['beam_uls_loads_table']=pd.DataFrame([{'Station x (m)':20.}]);s['girder_strand_layout_table']=pd.DataFrame([{'Left debond m':2.,'Right debond m':2.}]);before=s['beam_uls_loads_table'].copy();strands=s['girder_strand_layout_table'].copy();shear=s[sync.SHEAR].copy()
    monkeypatch.setattr(sb.st,'session_state',s);s[ap.BEAM_GIRDER_SYSTEM_SETTINGS_KEY]={'span_length_m':25.}
    sb._sync_beam_girder_span_to_existing_sources(s[ap.BEAM_GIRDER_SYSTEM_SETTINGS_KEY],previous_span_m=20.)
    assert s['section_parameters']['deck_long_rebar_top_end_m']==25.;assert 'parametric_i_girder_deck_long_rebar_top_end_m' not in s
    assert not any(flex(s)[a] or vt(s)[b] for a,b in sync.PAIRS)
    pd.testing.assert_frame_equal(s['beam_uls_loads_table'],before);pd.testing.assert_frame_equal(s['girder_strand_layout_table'],strands);pd.testing.assert_frame_equal(s[sync.SHEAR],shear)
    assert sync.audit(s,25.)['proposal'] is not None


def test_custom_offset_no_auto_resize(monkeypatch):
    s=example();s['section_parameters']['igird_end_sections'].update(left_end_x_m=.1,right_end_x_m=19.9)
    monkeypatch.setattr(sb.st,'session_state',s);sb._sync_beam_girder_span_to_existing_sources({'span_length_m':25.},previous_span_m=20.)
    assert s['section_parameters']['deck_long_rebar_top_end_m']==20.


def test_proposal_keeps_end_zone_lengths_and_spacing():
    s=example();p=sync.zone_proposal(s[sync.SHEAR],20.,25.)
    assert p.x_start_m.tolist()==[0,1.5,6,19,23.5];assert p.x_end_m.tolist()==[1.5,6,19,23.5,25]
    pd.testing.assert_frame_equal(p.drop(columns=['x_start_m','x_end_m']),s[sync.SHEAR].drop(columns=['x_start_m','x_end_m']))
    assert sync.zone_proposal(s[sync.SHEAR],20.,10.) is None
    bad=s[sync.SHEAR].copy();bad.loc[2,'x_start_m']=7
    assert sync.zone_proposal(bad,20.,25.) is None


def test_conflicts_conservative_and_raw_evidence_preserved():
    s=example();before=deepcopy(s[sync.VT]);assert len(sync.conflicts(s))==3
    assert not any(flex(s)[a] or vt(s)[b] for a,b in sync.PAIRS);assert s[sync.VT]==before
    with pytest.raises(ValueError):sync.reconcile(s,{a:True for a,b in sync.PAIRS},'')
    sync.reconcile(s,{a:True for a,b in sync.PAIRS},'QA ONLY / simulated drawing confirmation')
    assert not sync.conflicts(s);assert all(flex(s)[a] and vt(s)[b] for a,b in sync.PAIRS)
    assert flex(s)['bar_ld_mm']==600.;assert vt(s)['development_length_mm']==700.


def real_state():
    path=os.environ.get('CSP109_REAL_PROJECT_JSON')
    if not path:pytest.skip('Private 25m project is not distributed; set CSP109_REAL_PROJECT_JSON')
    project=project_from_json(Path(path).read_text());s={};apply_project_to_session_state(project,s);return s


def test_actual_project_audit_and_adoption_and_roundtrip():
    s=real_state();r=sync.audit(s,25.);assert len(sync.conflicts(s))==3
    assert r['deck']==[('top',0.,20.),('bottom',0.,20.)];assert r['proposal'] is not None
    assert any('20–25' in t for t in r['issues']);assert r['deck_proposal'] is not None
    before=project_from_session_state(s);assert before.metadata[sync.VT]['continuous_full_span_confirmed'] is True
    assert before.metadata[sync.FLEX]['bars_continuous_confirmed'] is False
    sync.adopt_layout(s,25.,deck=True,shear=True)
    after=project_from_session_state(s);assert after.section_parameters['deck_long_rebar_top_end_m']==25.
    assert not after.section_parameters['deck_long_rebar_top_right_anchored']
    assert after.metadata[sync.SHEAR][-1]['x_end_m']==25.
    for k in ('workflow_load_tables','girder_strand_layout_table'):
        assert before.metadata[k]==after.metadata[k]
    restored={};apply_project_to_session_state(after,restored);assert sync.audit(restored,25.)['proposal'] is None
    assert len(sync.conflicts(restored))==3


def test_actual_project_cut_scope_independent_of_anchorage_confirmation():
    s=real_state();active=ap._active_beam_uls_demand_dataframe_from_session(s)
    selected=active[(active['Station x (m)']==25.) & active['Case Name'].str.contains('/ Max /')]
    assert len(selected)==4
    route=ap._beam_uls_strength_route_from_state(s,is_bridge=True,is_building=False)
    def calc():
        _,cs,_=ap._beam_uls_final_composite_preparation(s);assert cs is not None
        f,_=ap._beam_uls_flexure_preview_dataframe(cs,selected,strength_route=route,prestress_force_stage='final',full_span_capacity=True,use_aashto_solver=True,apply_girder_development=True)
        return f
    initial=calc()
    sync.adopt_layout(s,25.,deck=True,shear=True)
    unconfirmed=calc()
    sync.reconcile(s,{a:True for a,b in sync.PAIRS},'QA only / counterfactual verified anchorage')
    final=calc()
    # CUT144: these rows are exact physical end faces, not a section check.
    # Anchorage still governs nearby interior stations and other checks.
    for result in (initial,unconfirmed,final):
        assert result['Capacity kN-m'].isna().all()
        assert result['Physical cut excluded'].eq(True).all()
        assert result['Status'].eq('NOT APPLICABLE').all()
        assert result['Demand kN-m'].eq(0).all()
        assert result['Utilization value'].isna().all()
