"""Confirmed exact physical cuts are outside Final Composite sectional flexure."""
import math, os
import pandas as pd
import pytest
from concrete_pmm_pro.ui import analysis_page as ap
from concrete_pmm_pro.ui import igird_member_results as mr
from concrete_pmm_pro.ui.igird_flexure_workspace import zero_L_are_cut_ends
from concrete_pmm_pro.ui.igird_case_review import controlling_result
from concrete_pmm_pro.visualization.igird_endcapacity132 import CUT_FLAG, cut_mask, decision, summary_row
from concrete_pmm_pro.visualization.igird_uls_coverage108 import source_audit

def test_cut_scope_does_not_accept_a_bearing_axis():
    from concrete_pmm_pro.analysis.igird_flexure_development import SETTINGS_KEY
    assert not zero_L_are_cut_ends({SETTINGS_KEY: {'left_extension_m': .55}},length=25)
    assert not zero_L_are_cut_ends({'section_parameters':{'igird_end_sections':{'enabled':True,'coordinate_mode':'custom','left_end_x_m':0.1,'right_end_x_m':24.9}}},length=25)

def test_not_applicable_does_not_govern_but_interior_failure_still_does():
    f=pd.DataFrame([{'Case':'A','Station x (m)':0.,'Governing x':'0 m','Status':'NOT APPLICABLE',CUT_FLAG:True,'Capacity kN-m':math.nan,'Utilization value':math.nan},
                    {'Case':'A','Station x (m)':.00001,'Governing x':'0.000 m','Status':'FAIL','Capacity kN-m':100.,'Utilization value':1.2},
                    {'Case':'A','Station x (m)':25.,'Governing x':'25 m','Status':'NOT APPLICABLE',CUT_FLAG:True,'Capacity kN-m':math.nan,'Utilization value':math.nan}])
    assert decision(f)['ratio']==1.2 and decision(f)['unavailable']==0
    assert decision(f)['status']=='FAIL'
    assert controlling_result(f,'Flexure')['ratio']==1.2
    f.loc[1,['Status','Utilization value']]=['PASS',.8]
    bundle={'section':{'flexure_preview_df':f,'Be_strength_verified':True},'interface':{'interface_status':'PASS'}}
    assert summary_row('G',bundle,length=25,separate_ends=True)['Overall']=='PASS'
    assert decision(f.loc[cut_mask(f)])['status']=='NOT CALCULATED'

def test_chart_zero_is_display_only():
    source=pd.DataFrame({'Case Name':['A']*3,'Station x (m)':[0.,12.,25.],'Mux':[100.,500.,-100.],'Vuy':[10.,1.,-10.]})
    frame=pd.DataFrame({'Case':['A']*3,'Station x (m)':[0.,12.,25.],'Governing x':['0 m','12 m','25 m'],'Status':['NOT APPLICABLE','PASS','NOT APPLICABLE'],
        'Numerical status':['NOT APPLICABLE','PASS','NOT APPLICABLE'],'Demand kN-m':[0.,500.,0.],
        'Capacity kN-m':[math.nan,1000.,math.nan],'Utilization value':[math.nan,.5,math.nan],CUT_FLAG:[True,False,True]})
    before=source.copy(deep=True)
    fig=ap._make_beam_uls_flexure_preview_figure(source,frame,code_label='AASHTO',member_length_m=25)
    from concrete_pmm_pro.visualization.igird_cut_zero133 import close_cut_ends
    close_cut_ends(fig,length=25)
    trace=next(t for t in fig.data if str(t.name).startswith('Demand Mux'))
    assert list(trace.y)==[0.,500.,0.]
    assert fig.layout.meta['unavailable_capacity']==[]
    from concrete_pmm_pro.visualization.span_coverage import coverage_note
    assert 'unavailable station' not in coverage_note(fig)
    for c in fig.layout.meta['cut_zero_plot133']['connections']:
        assert c['y'][0 if c['side']=='Left' else -1]==0.
    assert source_audit(source,frame,check='Flexure')['counts']=={'EXCLUDED CUT':2,'NUMERIC':1}
    pd.testing.assert_frame_equal(source,before)

@pytest.mark.skipif(not os.getenv('CSP109_REAL_PROJECT_JSON'),reason='Private original JSON not bundled')
def test_actual_25m_both_girders_all_cases():
    from test_igird_modelsync109 import real_state
    s=real_state();bank=s['igird_uls_member_bank']
    route=ap._beam_uls_strength_route_from_state(s,is_bridge=True,is_building=False)
    for name,expected in [('Left Exterior Girder',.6674552733),('Interior Girder 3',.6138380608)]:
        rows=bank[bank['Case Name'].str.startswith('BOBJ1 / '+name+' /')]
        before=rows.copy(deep=True)
        f=mr.calculate_member(s,rows,check_name='Flexure',route=route)['flexure_preview_df']
        end=f.loc[cut_mask(f)]
        assert len(f)==464 and len(end)==16
        assert set(end['Station x (m)'])=={0.,25.}
        assert end['Demand kN-m'].eq(0).all() and end['Utilization value'].isna().all()
        assert end['Capacity kN-m'].isna().all() and end['Plot φMn kN-m'].eq(0).all()
        assert decision(f)['ratio']==pytest.approx(expected)
        assert decision(f)['unavailable']==decision(f)['exceeded']==0
        assert source_audit(rows,f,check='Flexure')['counts']=={'EXCLUDED CUT':16,'NUMERIC':448}
        pd.testing.assert_frame_equal(rows,before)

        from concrete_pmm_pro.ui.igird_maxmin_charts import csi_bound_families,make_bound_figures,DEMAND_VIEW
        from concrete_pmm_pro.ui.igird_uls_report import make_package_figure
        package={'rows':rows,'result':{'flexure_preview_df':f}}
        family=csi_bound_families(rows)[0]
        figures=make_bound_figures(s,package,family=family,member=name,check_name='Flexure',code_label='AASHTO',view=DEMAND_VIEW)
        report=make_package_figure(s,package,member=name,check_name='Flexure',code_label='AASHTO')
        for fig in [*figures.values(),report]:
            if fig is None: continue
            demand_ends=[(float(x),float(y)) for t in fig.data if str(t.name).startswith(('Mux ','Demand Mux')) for x,y in zip(t.x,t.y) if x in (0.,25.)]
            assert demand_ends and all(y==0 for x,y in demand_ends)
            assert all(c['y'][0 if c['side']=='Left' else -1]==0 for c in fig.layout.meta['cut_zero_plot133']['connections'])
            assert all(d['x_m'] not in (0.,25.) for d in fig.layout.meta.get('unavailable_capacity',[]))
