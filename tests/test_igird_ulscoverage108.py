"""No invented resistance and exact station coordinates in stored ULS figures."""
import math
import pandas as pd
import pytest
from concrete_pmm_pro.visualization.igird_uls_coverage108 import result_stations, gap_rows, source_audit, audit_caption
from concrete_pmm_pro.ui import analysis_page as ap


def source():
    return pd.DataFrame([{'Active':True,'Case Name':c,'Station x (m)':x,'Mux':10.,'Vuy':20.,'Tu':30.,'Nu':0.,'Muy':0.,'Vux':0.,'Note':''} for c in ['A','B'] for x in [0.,12.34567,25.]])


def flex():
    return pd.DataFrame([{'Case':r['Case Name'],'Station x (m)':r['Station x (m)'],'Governing x':f"{r['Station x (m)']:.3f} m",'Capacity kN-m':100.,'Demand kN-m':10.,'Utilization value':.1,'Numerical status':'PASS','Status':'REVIEW'} for _,r in source().iterrows()])


def test_exact_coordinates_and_missing_result_break_flexure_path():
    raw=source(); checked=flex().drop(index=1); before=checked.copy(deep=True)
    fig=ap._make_beam_uls_flexure_preview_figure(raw,checked,code_label='QA',member_length_m=25.)
    paths=[t for t in fig.data if t.name=='φMn']
    assert len(paths)==2
    assert list(paths[0].x)==[0.,12.34567,25.] and math.isnan(paths[0].y[1])
    assert list(paths[1].x)==[0.,12.34567,25.] and list(paths[1].y)==[100.,100.,100.]
    assert not paths[0].connectgaps
    assert fig.layout.meta['unavailable_capacity'][0]['x_m']==12.34567
    pd.testing.assert_frame_equal(checked,before)


def test_audit_does_not_let_other_case_hide_missing_or_no_equilibrium():
    checked=flex().drop(index=1)
    checked.loc[2,['Capacity kN-m','Numerical status','Status']]=[float('nan'),'NO EQUILIBRIUM','FAIL']
    audit=source_audit(source(),checked,check='Flexure')
    assert audit['counts']=={'NUMERIC':4,'MISSING RESULT':1,'UNAVAILABLE':1}
    assert [x['numerical_status'] for x in audit['issues']]==['','NO EQUILIBRIUM']
    assert '4/6 numeric' in audit_caption(audit)


def test_audit_ignores_supplemental_and_does_not_choose_duplicate():
    f=flex(); f['Station type']='LOAD STATION'; f.loc[0,'Station type']='CAPACITY DIAGRAM'; f=pd.concat([f,f.iloc[[1]]],ignore_index=True)
    assert source_audit(source(),f,check='Flexure')['counts']=={'MISSING RESULT':1,'AMBIGUOUS RESULT':1,'NUMERIC':4}


def test_torsion_no_nearest_capacity_copy_on_end_sections():
    raw=source().loc[lambda f:f['Case Name']=='A'];checked=pd.DataFrame([{'Case':'A','Governing x':'12.346 m','Station x (m)':12.34567,'Section region':'I SECTION','φTn kN-m':100.,'φTcr kN-m':50.,'Threshold kN-m':12.5,'Demand kN-m':30.,'D/C value':.3,'Status':'REVIEW'}])
    fig=ap._make_beam_uls_torsion_capacity_figure(raw,checked,code_label='QA',member_length_m=25.)
    trace=next(t for t in fig.data if t.name=='±φTn')
    assert list(trace.x)==[0.,12.34567,25.]
    assert math.isnan(trace.y[0]) and trace.y[1]==100. and math.isnan(trace.y[2])
    assert len(fig.layout.meta['unavailable_capacity'])==2


def test_shear_gap_uses_exact_source_coordinates():
    raw=source().loc[lambda f:f['Case Name']=='A'];checked=pd.DataFrame([{'Case':'A','Governing x':f'{x:.3f} m','Source station x (m)':x,'φVn kN':200.,'φVc kN':100.,'Status':'REVIEW','D/C value':.1,'Demand kN':20.} for x in [0.,25.]])
    fig=ap._make_beam_uls_shear_capacity_figure(raw,checked,code_label='QA',compact_csi_legend=True,member_length_m=25.)
    trace=next(t for t in fig.data if t.name=='±φVn')
    assert list(trace.x)==[0.,12.34567,25.]
    assert math.isnan(trace.y[1])


def test_real_solver_cut_end_zero_capacity_and_tension_no_equilibrium():
    from test_igird_flexure_development import context, station
    from concrete_pmm_pro.analysis.igird_flexure_development import solve_developed_station
    from dataclasses import replace
    # Separate numerical control from chart coverage: at the cut, strand
    # credit is zero, and no arbitrary positive resistance may be drawn.
    ctx,families,cfg=context()
    result=station(ctx,families,cfg,0)
    assert result['phiMn_Nmm']==0
    assert all(s['fpx_limit_MPa']==0 for s in result['strand_trace'])
    families25=tuple(replace(f,right_bond_end_m=25.) for f in families)
    with pytest.raises(ValueError,match='No directional axial-flexural equilibrium'):
        solve_developed_station(ctx,families25,reference=ctx.solve(-1492.),x_m=25.,span_m=25.,nu_n=-1492.,precast_depth_mm=1500.,girder_fc_mpa=45.,settings=cfg,params={})
