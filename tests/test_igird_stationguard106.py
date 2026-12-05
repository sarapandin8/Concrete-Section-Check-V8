"""Reproduce the reported construction-flexure station mismatch without UI runtime."""
from copy import deepcopy
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import igird_end_sections as ends
from concrete_pmm_pro.ui import analysis_page as ap, igird_station_section as station
from concrete_pmm_pro.ui import csi_reference_analysis as csi, igird_member_results as members
from test_igird_endsection18 import model, demand, _route


def state25(**cfg):
    state = model(coordinate_mode='custom', left_end_x_m=0., right_end_x_m=20.)
    state['section_parameters'][ends.SETTINGS_KEY].update(cfg)
    state[ap.BEAM_GIRDER_SYSTEM_SETTINGS_KEY] = {'span_length_m':25.}
    return state


def test_construction_reproduction_blocked_before_geometry_or_solver(monkeypatch):
    state = state25()
    _, rows, _ = ap._beam_uls_construction_demand_from_state(state)
    assert rows['Station x (m)'].max() == 25.
    original = rows.copy(deep=True)
    config = deepcopy(state['section_parameters'])
    issue = station.station_domain_issue(state, rows, source='Automatic Construction ULS')
    assert '[0, 20]' in issue and '25 m' in issue and 'BLOCKED' in issue
    monkeypatch.setattr(station, 'at_station', lambda *a, **k: pytest.fail('invalid set reached geometry'))
    with pytest.raises(ValueError, match='Flexure source BLOCKED'):
        ap._beam_uls_flexure_preview_dataframe(state, rows, strength_route=_route(),
            prestress_force_stage='construction', full_span_capacity=True, use_aashto_solver=True, apply_girder_development=True)
    pd.testing.assert_frame_equal(rows, original)
    assert state['section_parameters'] == config


def test_span_mode_follows_25_m_and_custom_corrected_matches():
    auto = state25(coordinate_mode='span')
    custom = state25(right_end_x_m=25.)
    _, rows, _ = ap._beam_uls_construction_demand_from_state(auto)
    assert station.station_domain_issue(auto, rows) is None
    assert station.station_domain_issue(custom, rows) is None
    for x in [0., 1.625, 12.5, 23.375, 25.]:
        a,b=station.at_station(auto,x),station.at_station(custom,x)
        assert a[station.TRACE_KEY]==b[station.TRACE_KEY]
        assert a['section_geometry'].model_dump()==b['section_geometry'].model_dump()


@pytest.mark.parametrize('x',[25.01,-.01,float('nan'),float('inf'),None,'bad'])
def test_invalid_station_is_never_clipped(x):
    s=state25(right_end_x_m=25.)
    assert ends.station_domain_issue(s,[{'Station x (m)':x}],25.)


def test_custom_offsets_preserved_and_valid_subset_allowed():
    s=state25(left_end_x_m=.025,right_end_x_m=24.975)
    assert ends.station_domain_issue(s,[{'Station x (m)':.025},{'Station x (m)':24.975}],25.) is None
    assert ends.station_domain_issue(s,[{'Station x (m)':0.}],25.)
    assert ends.cut_ends(s['section_parameters'],25.)==(.025,24.975)


def test_invalid_end_config_and_disabled_route():
    s=state25(right_end_x_m=26.)
    assert 'invalid physical end coordinates' in ends.station_domain_issue(s,[{'Station x (m)':10}],25.)
    s['section_parameters'][ends.SETTINGS_KEY]['enabled']=False
    assert ends.station_domain_issue(s,[{'Station x (m)':10}],25.) is None


def test_final_member_guard_blocks_before_composite_solver(monkeypatch):
    s=state25(); rows=pd.DataFrame([demand(10.),demand(25.)]); original=rows.copy(deep=True)
    monkeypatch.setattr(ap,'_beam_uls_final_composite_preparation',lambda *a:pytest.fail('blocked member reached preparation'))
    result=members.calculate_member(s,rows,check_name='Flexure',route=_route())
    assert set(result)=={'error','messages'} and '25' in result['error']
    pd.testing.assert_frame_equal(rows,original)


def test_valid_reader_keeps_duplicate_station_rows(monkeypatch):
    s=state25(coordinate_mode='span'); rows=pd.DataFrame([demand(10.),demand(10.),demand(25.)]); original=rows.copy(deep=True)
    @csi.dataframe_reader('Flexure')
    def read(state,active_df):
        pd.testing.assert_frame_equal(active_df,original)
        return pd.DataFrame(), []
    read(s,rows)
    pd.testing.assert_frame_equal(rows,original)


def test_corrected_span_actual_flexure_solver_uses_all_rows():
    s=state25(coordinate_mode='span')
    rows=pd.DataFrame([demand(x,mux=800.) for x in (1.25,1.625,12.5,23.375,24.)])
    original=rows.copy(deep=True)
    result,_=ap._beam_uls_flexure_preview_dataframe(s,rows,strength_route=_route(),
        prestress_force_stage='construction',full_span_capacity=True,use_aashto_solver=True,apply_girder_development=True)
    assert len(result)==len(rows)
    assert result['Capacity kN-m'].notna().all()
    assert result['Section region'].tolist()==['LEFT SOLID END','LEFT TAPER','I SECTION','RIGHT TAPER','RIGHT SOLID END']
    pd.testing.assert_frame_equal(rows,original)
