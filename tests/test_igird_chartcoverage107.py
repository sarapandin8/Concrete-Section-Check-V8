"""Graph coverage on stored native rows; missing points remain NaN, never zero."""
import math
import pandas as pd
import pytest
from concrete_pmm_pro.visualization.igird_sls53 import stress_figure, stress_coverage_message

@pytest.fixture
def case():
    raw=pd.DataFrame({'Station x (m)':[0.,10.,10.,25.], 'CSI source row':[4,5,6,7]})
    rows=[]
    for comp in ['Precast beam','CIP / topping']:
        for fiber in ['Top','Bottom']:
            for i,row in raw.iterrows():
                rows.append({**row.to_dict(),'Concrete component':comp,'Fiber':fiber,'Total stress (MPa)':float(i+1)})
    return {'raw':raw,'split':pd.DataFrame(rows),'checks':[], 'limits':{comp:{'compression':20.,'x':[0.,25.],'tension':[3.,3.]} for comp in ['Precast beam','CIP / topping']}}

@pytest.mark.parametrize('component',['Precast beam','CIP / topping'])
def test_missing_before_after_row_not_masked_by_other_face(case,component):
    data=case['split'];case['split']=data.loc[~((data['CSI source row']==5)&(data['Concrete component']==component)&(data['Fiber']=='Top'))].copy()
    before=case['split'].copy(deep=True)
    fig=stress_figure(case,stage='Service stage',component=component,span_m=25.)
    top=next(t for t in fig.data if t.name=='Top fiber')
    assert list(top.x)==[0.,10.,10.,25.]
    assert list(top.y)[0]==1. and math.isnan(top.y[1]) and top.y[2]==3. and top.y[3]==4.
    assert top.connectgaps is False
    assert fig.layout.meta['sls_plot_rows']=={'expected_per_fiber':4,'finite_top':3,'finite_bottom':4,'station_coordinates':3}
    summary, warning=stress_coverage_message(fig)
    assert 'Top 3/4' in summary and 'Incomplete stress' in warning
    pd.testing.assert_frame_equal(case['split'],before)

@pytest.mark.parametrize('bad',['missing','duplicate','wrong_station'])
def test_missing_or_ambiguous_fiber_source_remains_unavailable(case,bad):
    data=case['split']; mask=(data['Concrete component']=='Precast beam')&(data['Fiber']=='Bottom')
    if bad=='missing':case['split']=data.loc[~mask].copy()
    elif bad=='duplicate':case['split']=pd.concat([data,data.loc[mask].iloc[:1]],ignore_index=True)
    else:case['split'].loc[mask&(data['CSI source row']==4),'Station x (m)']=1.
    fig=stress_figure(case,stage='Service stage',component='Precast beam',span_m=25.)
    bottom=next(t for t in fig.data if t.name=='Bottom fiber')
    assert math.isnan(bottom.y[0]); assert stress_coverage_message(fig)[1]


def test_previous_span_is_not_stretched(case):
    fig=stress_figure(case,stage='Service stage',component='Precast beam',span_m=30.)
    assert list(fig.layout.xaxis.range)==[0.,30.]
    assert 'x=0–25 m' in stress_coverage_message(fig)[1]
    assert all(max(t.x)==25 for t in fig.data if t.name in {'Top fiber','Bottom fiber'})
