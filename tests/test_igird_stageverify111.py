"""Station-local preview checks; private actual project supplied through env."""
from copy import deepcopy
from pathlib import Path
import math
import pandas as pd
import pytest
from concrete_pmm_pro.io.project_io import project_from_json,apply_project_to_session_state
from concrete_pmm_pro.io import girder_sls_import as imp
from concrete_pmm_pro.serviceability.igird_stage111 import StationModel,model
from concrete_pmm_pro.serviceability.girder_sls_load_components import SLSAutoLoadBreakdown, simple_span_udl_moment_kNm,two_point_lifting_moment_kNm
from concrete_pmm_pro.ui import analysis_page as ap,igird_sls53_results as results
from concrete_pmm_pro.visualization.igird_sls53 import stress_figure
from test_igird_modelsync109 import real_state


def seed():
    state={};apply_project_to_session_state(project_from_json((Path(__file__).resolve().parents[1]/'qa/evidence/igird_vtqa1/hypothetical_verified_input_qa.json').read_text()),state)
    state['girder_strand_layout_table']=pd.DataFrame([{'Active':True,'Group ID':'A','No. Strands':4,'Strand Size':'12.7 mm','y_mm_from_bottom':100.,'Left debond m':2.,'Right debond m':2.,'Debonded strand nos':'1,3','Pe_transfer/strand_kN':120.,'Pe_construction/strand_kN':110.,'Pe_eff_final/strand_kN':100.},{'Active':True,'Group ID':'B','No. Strands':2,'Strand Size':'12.7 mm','y_mm_from_bottom':300.,'Left debond m':0.,'Right debond m':0.,'Debonded strand nos':'','Pe_transfer/strand_kN':100.,'Pe_construction/strand_kN':90.,'Pe_eff_final/strand_kN':80.}])
    state['igird_flexure_development_settings']={'left_extension_m':0.,'right_extension_m':0.}
    return state


def test_transfer_ramp_and_force_weighted_centroid():
    s=seed();m=model(s,20.);assert m
    for x in (0.,20.):assert m.prestress(x,'Transfer stage')[:2]==(0.,None)
    assert m.prestress(.381,'Transfer stage')[:2]==pytest.approx((220.,(120.*100+100.*300)/220))
    assert m.prestress(.762,'Transfer stage')[0]==pytest.approx(440.)
    assert m.prestress(2.,'Transfer stage')[0]==pytest.approx(440.)
    assert m.prestress(2.381,'Transfer stage')[0]==pytest.approx(560.)
    assert m.prestress(2.762,'Transfer stage')[0]==pytest.approx(680.)
    assert m.prestress(10.,'Construction stage')[0]==pytest.approx(620.)
    assert m.prestress(10.,'Service stage')[0]==pytest.approx(560.)
    for x in (.381,.762,2.,2.381,2.762,10.):assert m.prestress(x,'Transfer stage')[0]==pytest.approx(m.prestress(20-x,'Transfer stage')[0])
    assert {0.,.762,2.,2.762,20.}.issubset(set(round(x,9) for x in m.candidates()))


def test_constant_area_gravity_matches_old_udl_and_lifting(monkeypatch):
    s=seed();monkeypatch.setattr(ap.st,'session_state',s);m=StationModel(s,20.)
    system=ap._beam_girder_system_settings_for_analysis();w=m.geometry_at(0.)[1]['Section Acp mm2']/1e6*system.concrete_unit_weight_kN_m3
    for stage,label,factor in [('Transfer stage','Girder self-weight',1.),('Lifting stage','Precast unit self-weight × lifting IF',max(system.lifting_impact_factor,1.))]:
        breakdown=SLSAutoLoadBreakdown(stage,((label,w*factor),))
        for x in (0.,1.,3.,10.,19.,20.):
            actual=m.gravity(x,breakdown,system,stage)[0]
            expected=simple_span_udl_moment_kNm(w,x,20.) if stage=='Transfer stage' else two_point_lifting_moment_kNm(w*factor,x,20.,system.lifting_point_ratio)
            assert actual==pytest.approx(expected,abs=1e-8)


def test_stage_force_invalid_and_scope():
    s=seed();s['girder_strand_layout_table'].loc[0,'Pe_transfer/strand_kN']=float('nan')
    with pytest.raises(ValueError,match='Pe_transfer'):StationModel(s,20.).prestress(0.,'Transfer stage')
    s['igird_flexure_development_settings']['left_extension_m']=.2
    with pytest.raises(ValueError,match='extension'):StationModel(s,20.)
    s['section_preset_key']='rectangular';assert model(s,20.) is None


def test_actual_25m_local_geometry_gravity_and_native_sls(monkeypatch):
    s=real_state();monkeypatch.setattr(ap.st,'session_state',s);m=model(s,25.);assert m
    expected_vol=.52*25+(.9-.52)*(3+.25)
    assert m.area_integrals(25.)[0]==pytest.approx(expected_vol,abs=1e-9)
    for x,area in [(0.,900000.),(1.625,710000.),(12.5,520000.),(25.,900000.)]:
        assert m.basis_at(x)[0].bases['precast_gross'].area_mm2==pytest.approx(area)
    before=deepcopy(s[imp.BANK_KEY]);strands=deepcopy(s['girder_strand_layout_table'])
    for member in imp.members(before):
        imp.activate_member(s,member);r=results.calculate();assert len(r['stages'])==4
        for stage,entry in r['stages'].items():
            for case in entry['cases'].values():
                raw=case['raw'];split=case['split'];assert raw['Station model review'].notna().all()
                assert all(row['Status'] in ('REVIEW','Preview FAIL') for row in case['checks'])
                assert raw['Station x (m)'].min()==0. and raw['Station x (m)'].max()==25.
                assert raw.loc[raw['Station x (m)'].isin([0.,25.]),'Pe stage (kN)'].eq(0.).all()
                if stage=='Service stage':
                    assert len(raw)==58 and len(split)==232 and raw['Auto Mx (kN-m)'].eq(0.).all()
                    assert (split['Locked-in Mx (kN-m)']+split['Composite Mx (kN-m)']).tolist()==pytest.approx(split['External total Mx (kN-m)'].tolist())
                else:
                    assert len(raw)==(47 if stage=='Lifting stage' else 45) and .762 in raw['Station x (m)'].values
                    if stage=='Lifting stage':
                        a=.55
                        assert set([a,25-a]).issubset(set(raw['Station x (m)']))
                        expected=-.9*24.5*1.1*a*a/2
                        assert raw.loc[raw['Station x (m)'].isin([a,25-a]),'Auto Mx (kN-m)'].tolist()==pytest.approx([expected,expected])
                    assert raw.loc[raw['Station x (m)'].eq(0.),'SLS station basis A (mm2)'].iloc[0]==900000.
                for comp in case['limits']:
                    fig=stress_figure(case,stage=stage,component=comp,span_m=25.)
                    for trace in fig.data:
                        if trace.name in ('Top fiber','Bottom fiber'):
                            assert len(trace.x)==len(raw) and min(trace.x)==0 and max(trace.x)==25
        assert r['stages']['Lifting stage']['summary']['Utilization']==pytest.approx(2.7707065430962405)
    key=['Girder','Case Name','Station x (m)']
    pd.testing.assert_frame_equal(before.sort_values(key).reset_index(drop=True),s[imp.BANK_KEY].sort_values(key).reset_index(drop=True));pd.testing.assert_frame_equal(strands,s['girder_strand_layout_table'])
