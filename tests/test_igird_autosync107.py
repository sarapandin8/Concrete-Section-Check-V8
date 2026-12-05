"""Span edit regression: only proven full-span geometry is automatically resized."""
from copy import deepcopy
import json
import os
from pathlib import Path
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import igird_end_sections as ends
from concrete_pmm_pro.ui import analysis_page as ap, section_builder as sb, igird_station_section as station
from concrete_pmm_pro.io.project_io import apply_project_to_session_state, project_from_session_state, project_from_json, project_to_json
from test_igird_endsection18 import model, demand, _route

KEY=ends.SETTINGS_KEY

def legacy(**changes):
    state=model(coordinate_mode='custom', left_end_x_m=0., right_end_x_m=20.)
    state['section_parameters']['girder_length_mm']=20000.
    state['section_parameters'][KEY].update(changes)
    state[ap.BEAM_GIRDER_SYSTEM_SETTINGS_KEY]={'span_length_m':20.}
    return state

@pytest.mark.parametrize('new',[25.,15.])
@pytest.mark.parametrize('mode',['custom','span',None])
def test_full_span_resizes_only_end_coordinates_and_invalidates_reviews(new,mode):
    s=legacy(coordinate_mode=mode); p=s['section_parameters']; original=deepcopy(p)
    updated=ends.sync_span_coordinates(p,20.,new)
    assert p==original
    assert updated[KEY]['coordinate_mode']=='span'
    assert ends.cut_ends(updated,new)==(0.,new)
    for k in ['left_solid_m','right_solid_m','left_taper_m','right_taper_m','width_mm']:
        assert updated[KEY][k]==original[KEY][k]
    assert not any(updated[KEY][k] for k in ['hoop_confirmed','d_region_confirmed','load_reference_confirmed'])
    assert ends.sync_span_coordinates(updated,new,new)==updated

@pytest.mark.parametrize('cfg',[
    {'left_end_x_m':.025,'right_end_x_m':19.975},
    {'right_end_x_m':19.975}, {'left_end_x_m':.025},
    {'right_end_x_m':0.}, {'right_end_x_m':None},
    {'right_end_x_m':float('inf')}, {'coordinate_mode':'unknown'}, {'enabled':False},
])
def test_preserve_custom_or_invalid(cfg):
    p=legacy(**cfg)['section_parameters']; before=deepcopy(p)
    assert ends.sync_span_coordinates(p,20.,25.)==before
    assert p==before

@pytest.mark.parametrize('old,new',[(None,25.),(25.,25.),(22.,25.),(20.,float('inf')),(20.,0.)])
def test_no_assumption_for_unproven_span_change(old,new):
    p=legacy()['section_parameters']
    assert ends.sync_span_coordinates(p,old,new)==p


def test_missing_endpoint_is_not_inferred():
    p=legacy()['section_parameters']; del p[KEY]['right_end_x_m']
    assert ends.sync_span_coordinates(p,20.,25.)==p


def test_section_builder_sync_real_construction_and_source_preservation(monkeypatch):
    s=legacy(); s['section_parameters_preset_key']='parametric_i_girder'
    s['beam_uls_loads_table']=pd.DataFrame([demand(0.),demand(20.)]); before=s['beam_uls_loads_table'].copy(deep=True)
    s['beam_sls_loads_table']=pd.DataFrame([{'Station x (m)':20.,'Mx':100.}]); sls=s['beam_sls_loads_table'].copy(deep=True)
    monkeypatch.setattr(sb.st,'session_state',s)
    s[ap.BEAM_GIRDER_SYSTEM_SETTINGS_KEY]={'span_length_m':25.}
    sb._sync_beam_girder_span_to_existing_sources(s[ap.BEAM_GIRDER_SYSTEM_SETTINGS_KEY],previous_span_m=20.)
    assert s['section_parameters']['girder_length_mm']==25000.
    assert s['girder_prestress_system_settings']['span_length_m']==25.
    assert ends.cut_ends(s['section_parameters'],25.)==(0.,25.)
    _,rows,_=ap._beam_uls_construction_demand_from_state(s)
    assert rows['Station x (m)'].max()==25.
    assert station.station_domain_issue(s,rows) is None
    chosen=pd.DataFrame([demand(x,mux=800.) for x in (1.25,1.625,12.5,23.375,24.)])
    result,_=ap._beam_uls_flexure_preview_dataframe(s,chosen,strength_route=_route(),prestress_force_stage='construction',full_span_capacity=True,use_aashto_solver=True,apply_girder_development=True)
    assert result['Capacity kN-m'].notna().all()
    assert result['Section region'].tolist()==['LEFT SOLID END','LEFT TAPER','I SECTION','RIGHT TAPER','RIGHT SOLID END']
    pd.testing.assert_frame_equal(s['beam_uls_loads_table'],before)
    pd.testing.assert_frame_equal(s['beam_sls_loads_table'],sls)
    restored={'igird_end18_source':{'old':True},'igird_end18_use_loads_span':False,'section_assembly_span_length_m_input':999.}
    apply_project_to_session_state(project_from_json(project_to_json(project_from_session_state(s))),restored)
    assert ends.cut_ends(restored['section_parameters'],25.)==(0.,25.)
    assert 'igird_end18_source' not in restored and 'igird_end18_use_loads_span' not in restored
    assert 'section_assembly_span_length_m_input' not in restored


def test_shrinking_span_blocks_existing_overlength_source():
    s=legacy();s['section_parameters']=ends.sync_span_coordinates(s['section_parameters'],20.,15.)
    rows=[{'Station x (m)':20.}];before=deepcopy(rows)
    assert 'BLOCKED' in ends.station_domain_issue(s,rows,15.)
    assert rows==before


def test_user_json_full_span_source_if_available():
    path=os.environ.get('CSP107_REAL_PROJECT_JSON')
    if not path:pytest.skip('Set CSP107_REAL_PROJECT_JSON for private legacy JSON regression')
    raw=json.loads(Path(path).read_text());p=raw['section_parameters']; old=raw['metadata'][ap.BEAM_GIRDER_SYSTEM_SETTINGS_KEY]['span_length_m']
    assert old==20. and p[KEY]['coordinate_mode']=='custom'
    assert ends.cut_ends(p,old)==(0.,20.)
    updated=ends.sync_span_coordinates(p,old,25.)
    assert ends.cut_ends(updated,25.)==(0.,25.) and updated[KEY]['coordinate_mode']=='span'
    assert p[KEY]['right_end_x_m']==20.


def test_assembly_panel_passes_old_span_to_sync(monkeypatch):
    """Exercise the actual assembly panel dispatch; widget return values are simulated."""
    from contextlib import nullcontext
    s=legacy();s['section_parameters_preset_key']='parametric_i_girder'
    monkeypatch.setattr(sb.st,'session_state',s)
    def number(label, **kwargs):
        return 25. if label=='Span length L (m)' else kwargs.get('value',0.)
    monkeypatch.setattr(sb.st,'number_input',number)
    monkeypatch.setattr(sb.st,'container',lambda *a,**k:nullcontext())
    monkeypatch.setattr(sb.st,'columns',lambda spec,*a,**k:[nullcontext() for _ in range(spec if isinstance(spec,int) else len(spec))])
    monkeypatch.setattr(sb.st,'markdown',lambda *a,**k:None)
    sb._render_bridge_section_assembly_panel({'key':'parametric_i_girder'},sb._analysis_mode_from_session_state())
    assert ends.cut_ends(s['section_parameters'],25.)==(0.,25.)
    assert s['section_parameters'][KEY]['coordinate_mode']=='span'
    assert s[ap.BEAM_GIRDER_SYSTEM_SETTINGS_KEY]['span_length_m']==25.
