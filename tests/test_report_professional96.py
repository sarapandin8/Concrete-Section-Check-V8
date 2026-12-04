"""Report-only source parity and print regressions, no UI or solver runtime."""
from types import SimpleNamespace
import pandas as pd
import pytest
from concrete_pmm_pro.reporting.workflow_figures import beam, utilization, stress_points, plottable
from concrete_pmm_pro.reporting.bg40_print import prepare_print_figure
from concrete_pmm_pro.reporting.span_figures import prepare_span_figure
from concrete_pmm_pro.reporting.report_figures import build_report_figure_context
from concrete_pmm_pro.reporting.curve_identity import curve_groups, station_mode

SPEC={'kind':'workflow82','plot':'beam','plot_check':'Shear','title':'Shear resistance and utilization'}

def source():
    return pd.DataFrame([{'Case':'Strength I','Stage':'Final','Source ItemType':bound,'Source row set':1,
                          'Station x (m)':x,'Demand kN':v,'φVn kN':300.,'D/C value':abs(v)/300,
                          'Overall D/C value':max(.9,abs(v)/300),'Transverse D/C value':.9}
                         for bound,values in [('Max',[10.,220.,20.]),('Min',[-30.,-250.,-20.])]
                         for x,v in zip([0.,5.,10.],values)])


def test_bounds_separate_and_stored_ratios_preserved():
    data=source(); before=data.copy(deep=True)
    f=beam(data,SPEC)
    for bound,values in [('Max',[10.,220.,20.]),('Min',[30.,250.,20.])]:
        d=[t for t in f.data if f'Source ItemType={bound}' in t.name and t.name.endswith('|Demand|')]
        assert len(d)==1 and list(d[0].x)==[0,5,10] and list(d[0].y)==values
        assert d[0].mode=='lines+markers'
    assert len([t for t in f.data if t.name.endswith('Overall D/C value')])==2
    assert len([t for t in f.data if t.name.endswith('Transverse D/C value')])==2
    pd.testing.assert_frame_equal(data,before)


def test_duplicate_rows_do_not_form_an_invented_curve():
    data=pd.concat([source(),source().iloc[[1]].assign(**{'Demand kN':155.,'D/C value':.517})],ignore_index=True)
    f=beam(data,SPEC)
    assert len(f.layout.meta['ambiguous_station_groups'])==1
    t=next(t for t in f.data if 'Source ItemType=Max' in t.name and t.name.endswith('|Demand|'))
    assert list(t.x)==[0,5,5,10] and list(t.y)==[10,220,155,20] and t.mode=='markers'
    assert all(t.mode=='lines+markers' for t in f.data if 'Source ItemType=Min' in t.name)
    p=prepare_print_figure(f,SPEC,compact=True)
    assert 'points only' in p.caption
    assert p.figure.data[0].name=='C1 | |Demand|'
    assert 'Source ItemType=Max' in f.data[0].name


def test_stage_and_row_set_have_independent_paths():
    data=source(); more=data.assign(Stage='Transfer'); further=data.assign(**{'Source row set':2})
    groups=curve_groups(pd.concat([data,more,further]))
    assert len(groups)==6 and all(len(rows)==3 for _,rows in groups)


def test_missing_coordinates_and_infinite_values_are_not_plotted_as_valid():
    data=source().iloc[:3].copy(); data.loc[1,'Station x (m)']=float('nan'); data.loc[2,'Demand kN']=float('inf')
    f=beam(data,SPEC)
    assert f.layout.meta['missing_coordinate_count']==1
    assert f.data[0].mode=='markers' and pd.isna(f.data[0].y[1])
    p=prepare_print_figure(f,SPEC)
    assert '1 stored row(s) lack a finite station' in p.caption
    assert not plottable(pd.DataFrame({'D/C':[float('inf'),float('nan')]}))


def test_utilization_combined_components_include_overall_and_separate_cases():
    f=utilization(source(),'Combined shear and torsion',beam_stations=True)
    assert len(f.layout.meta['source_cases'])==2
    assert len([t for t in f.data if t.name.endswith('Overall D/C value')])==2
    f=prepare_span_figure(f,{'beam_girder_system_settings':{'span_length_m':10}}, {'kind':'workflow82','plot':'beam'})
    assert f.layout.xaxis.range==(0,10)
    assert all(r['left_end_available'] and r['right_end_available'] for r in f.layout.meta['span_coverage']['series'])


def test_stress_point_groups_keep_stage_and_case_but_not_each_fiber_as_case():
    data=pd.DataFrame([{'Case':'S1','Stage':stage,'point_name':point,'total_stress_MPa':v,'limit_MPa':20.}
                        for stage in ('Transfer','Final') for point,v in [('Top',-10),('Bottom',-5)]])
    f=stress_points(data,'Service stress'); assert len(f.data)==4
    assert len(f.layout.meta['source_cases'])==2
    assert list(f.data[0].x)==['Top','Bottom']


def test_read_only_report_figure_context_does_not_modify_source_warnings():
    pmm=SimpleNamespace(warnings=['PMM']); dc=SimpleNamespace(warnings=['D/C'])
    state={'rc_pmm_result':pmm,'rc_demand_capacity_result':dc}
    for _ in range(2): assert build_report_figure_context(state).pmm_warning_count==2
    assert pmm.warnings==['PMM'] and dc.warnings==['D/C']


def test_imported_action_overview_preserves_signed_source_and_duplicate_rows():
    from concrete_pmm_pro.reporting.bg40_figures import actions_from_rows
    data=source().rename(columns={'Case':'Case Name','Demand kN':'Vuy'})
    data=data.assign(Mux=data.Vuy*2,Tu=data.Vuy/10,Nu=data.Vuy*3)
    data=pd.concat([data,data.iloc[[1]].assign(Vuy=123.)])  # duplicate original index
    before=data.copy(deep=True)
    fig=actions_from_rows(data,'QA girder')
    assert len(fig.data)==8
    assert fig.data[2].mode=='markers' and list(fig.data[2].x)==[0,5,5,10]
    assert list(fig.data[2].y)==[10,220,123,20]
    assert list(fig.data[3].y)==[-30,-250,-20]
    assert len(fig.layout.meta['source_cases'])==2
    pd.testing.assert_frame_equal(data,before)
