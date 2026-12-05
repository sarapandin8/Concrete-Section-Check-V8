import numpy as np
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import slab_shell56 as engine
from concrete_pmm_pro.analysis.slab_connections59 import INCLUDED
from concrete_pmm_pro.visualization.slab_shell56 import ALL_CASES,element_envelope,plan_figure
from concrete_pmm_pro.visualization.slab_smooth116 import MODES,steel_envelope
from concrete_pmm_pro.visualization.slab_visual117 import *
from test_slab_shell56 import model_state


@pytest.fixture(scope='module')
def result():return engine.calculate(model_state())


def test_exact_envelope_record_is_same_in_every_display_mode(result):
    before=result['rows'].copy(deep=True);selected=element_envelope(result)
    for elem,r in selected.iterrows():
        source=source_records(result,elem);r=r.copy();r['AreaElem']=elem
        i=default_record(source,r);assert i is not None
        for k in IDENTITY:
            if k in r:assert (pd.isna(r[k]) and pd.isna(source.loc[i,k])) or r[k]==source.loc[i,k]
    for mode in MODES:
        fig=plan_figure(result,display_mode=mode)
        token=context_token(result,'Overall section',ALL_CASES);add_pick_points(fig,result,token)
        t=next(t for t in fig.data if t.name=='Inspect element');assert len(t.x)==len(result['geometry'].elements)
        assert selection_element({'selection':{'points':[{'customdata':list(t.customdata[0])}]}},token,result['geometry'].elements)==t.customdata[0][2]
    pd.testing.assert_frame_equal(before,result['rows'])


def test_selection_rejects_old_context_multiple_points_and_non_source_data(result):
    elem=next(iter(result['geometry'].elements));token=context_token(result,'Overall section',ALL_CASES)
    event={'selection':{'points':[{'customdata':[TAG,token,elem]}]}}
    assert selection_element(event,token,[elem])==elem
    assert selection_element(event,context_token(result,'Top longitudinal',ALL_CASES),[elem]) is None
    assert selection_element(event,context_token(result,'Overall section','U1A'),[elem]) is None
    assert selection_element(event,token,['other']) is None
    assert selection_element({'selection':{'points':[{'x':0,'y':0}]}},token,[elem]) is None
    assert selection_element({'selection':{'points':event['selection']['points']*2}},token,[elem]) is None


def test_step_identity_and_no_fallback(result):
    rows=source_records(result,'1-1','U1A');r=rows.iloc[0].copy();r['StepNum']=1.
    r2=r.copy();r2['StepNum']=2.
    rows=pd.DataFrame([r,r2],index=[20,21]);assert default_record(rows,r2)==21
    r2['StepNum']=3.;assert default_record(rows,r2) is None
    r2['StepNum']=np.nan;rows.loc[21,'StepNum']=np.nan;assert default_record(rows,r2)==21
    assert default_record(pd.concat([rows,rows.iloc[1:]]),r2) is None


def test_local_section_actual_depth_and_mat_values(result):
    row=result['rows'].iloc[0].copy();row['Thickness (mm)']=410.
    t=mat_table(result,row);steel=result['steel'];np.testing.assert_allclose(t['As provided (mm²/m)'],steel.area)
    np.testing.assert_allclose(t['Clear cover (mm)'],steel.centre-steel.diameter/2)
    fig=section_figure(result,row);assert fig.layout.meta['strip_width_mm']==1000
    concrete=[s for s in fig.layout.shapes if s.type=='rect' and s.x0==0];assert len(concrete)==2 and all(s.y1==410 for s in concrete)
    a=action_table(row);assert a.loc[1,'M1 (kN·m/m)']==row.Mx
    row[INCLUDED]=False;row[GROUPS[0]+' As required (mm²/m)']=1234
    assert mat_table(result,row)['As required (mm²/m)'].isna().all()
    assert mat_table(result,row)['D/C'].isna().all()
    assert source_records(result,'unknown').empty


def test_steel_envelope_copies_full_identity(result):
    r={**result,'rows':result['rows'].copy(deep=True)}
    group=GROUPS[0];c=group+' As required (mm²/m)';rows=r['rows'];rows['StepNum']=np.arange(len(rows))%8
    # Retain existing complete groups; same original result identity but use
    # one consistent step number per native case/step for this fixture.
    rows['StepNum']=rows.groupby(['OutputCase','StepType']).ngroup()
    s=steel_envelope(r,group,ALL_CASES)
    for elem,row in s.dropna(subset=['Map D/C']).iterrows():
        row=row.copy();row['AreaElem']=elem;native=source_records(r,elem)
        i=default_record(native,row);assert i is not None
        assert row['Map D/C']==native.loc[i,c]
