from copy import deepcopy
import pandas as pd
import pytest
from concrete_pmm_pro.serviceability import igird_loss_span110 as loss
from concrete_pmm_pro.ui import analysis_page as ap, section_builder as sb, igird_sls53_results as sls
from concrete_pmm_pro.reporting import analysis_current71
from concrete_pmm_pro.io.project_io import project_from_session_state, apply_project_to_session_state
from concrete_pmm_pro.visualization.igird_uls_coverage108 import source_audit
from test_igird_modelsync109 import real_state


def test_actual_resize_keeps_source_and_rejects_stale_pe(monkeypatch):
    s=real_state(); old=deepcopy(s['girder_strand_layout_table']); bank=deepcopy(s['igird_uls_member_bank']); oldproject=project_from_session_state(s)
    monkeypatch.setattr(sb.st,'session_state',s)
    sb._sync_beam_girder_span_to_existing_sources({'span_length_m':30.},previous_span_m=25.)
    assert loss.issue(s);assert s[loss.KEY]['span_m']==30.
    pd.testing.assert_frame_equal(s['girder_strand_layout_table'],old);pd.testing.assert_frame_equal(s['igird_uls_member_bank'],bank)
    monkeypatch.setattr(ap.st,'session_state',s)
    with pytest.raises(ValueError,match=r'span(?: or strand layout)? change'):sls.calculate()
    assert not analysis_current71.current_uls_cache(s)
    s['beam_girder_system_settings']={**s['beam_girder_system_settings'],'span_length_m':30.}
    saved=project_from_session_state(s); restored={};apply_project_to_session_state(saved,restored)
    assert loss.issue(restored) and restored[loss.KEY]==s[loss.KEY]
    restored['girder_prestress_loss_force_state_table']=pd.DataFrame([{'Group ID':'stale'}])
    apply_project_to_session_state(oldproject,restored)
    assert not loss.issue(restored) and loss.KEY not in restored and 'girder_prestress_loss_force_state_table' not in restored


def test_apply_requires_valid_current_force_states():
    row={'Active':True,'Group ID':'R1','No. Strands':3,'y_mm_from_bottom':75.,'Pe_transfer/strand_kN':120.,'Pe_construction/strand_kN':115.,'Pe_eff_final/strand_kN':100.}
    s={'section_preset_key':'parametric_i_girder','section_parameters':{'girder_length_mm':25000},'girder_strand_layout_table':[row]}
    loss.invalidate(s,20,25);assert loss.issue(s)
    loss.applied(s,[{**row,'QA status':'REVIEW'}],method='manual');assert loss.issue(s)
    loss.applied(s,[{**row,'QA status':'OK','Pe_eff_final/strand_kN':90}],method='manual');assert loss.issue(s)
    loss.applied(s,[{**row,'QA status':'OK'}],method='manual');assert not loss.issue(s)
    s['section_parameters']['girder_length_mm']=20000;assert loss.issue(s)


def test_no_change_no_marker_and_non_igird():
    s={'section_preset_key':'parametric_i_girder','girder_strand_layout_table':[{'Active':True}]}
    loss.invalidate(s,25,25);assert loss.KEY not in s
    s['section_preset_key']='other';loss.invalidate(s,25,30);assert loss.KEY not in s


def test_exact_source_station_unavailable_shear_and_torsion():
    s=real_state(); rows=ap._active_beam_uls_demand_dataframe_from_session(s);rows=rows.loc[rows['Station x (m)'].eq(20.5625)].iloc[:2]
    assert len(rows)==2
    route=ap._beam_uls_strength_route_from_state(s,is_bridge=True,is_building=False)
    for check,fn in [('Shear',ap._beam_uls_shear_check_dataframe),('Torsion',ap._beam_uls_torsion_check_dataframe)]:
        frame=fn(s,rows,strength_route=route);audit=source_audit(rows,frame,check=check)
        assert frame['Station x (m)'].eq(20.5625).all()
        assert not audit['counts'].get('MISSING RESULT',0),audit
        assert sum(audit['counts'].values())==len(rows)
