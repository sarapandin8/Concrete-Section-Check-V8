from copy import deepcopy
import numpy as np
import pandas as pd
import pytest
import plotly.graph_objects as go
from types import SimpleNamespace
from concrete_pmm_pro.visualization.slab_visualpro128 import comparison,add_isolines
from concrete_pmm_pro.analysis import slab_integrated122 as joint, slab_advisor118 as a
from test_slab_integrated122 import service_for
from test_slab_design66 import example


def cell(x):return np.array([[x,0.],[x+1,0.],[x+1,1.],[x,1.]])


def test_isolines_no_missing_or_cross_class():
    elements={k:cell(i) for i,k in enumerate('abcde')};r={'geometry':SimpleNamespace(elements=elements)}
    s=pd.DataFrame({'Map D/C':[.2,.8,1.2,1.8,1.4],'Map incomplete':[False,False,False,False,True]},index=list(elements))
    f=add_isolines(go.Figure(),r,s,[.5,1,1.5]);assert [t.name for t in f.data]==['Isoline 0.5','Isoline 1.5']
    for t in f.data:
        x=np.asarray(t.x,float);x=x[np.isfinite(x)]
        assert (x<=2).all() if t.name=='Isoline 0.5' else ((x>=2)&(x<=4)).all()

@pytest.fixture
def study():
    r,p=example(m=5,spacing=150);r['fingerprint']='QA128';r['rows']=pd.concat([r['rows'].iloc[[0]]]*4,ignore_index=True).assign(Area='A',StepNum=0,Joint=['1','2','3','4'],**{'X (m)':[0.,1.,1.,0.],'Y (m)':[0.,0.,1.,1.]})
    r['geometry']=SimpleNamespace(elements={r['rows'].AreaElem.iloc[0]:cell(0)},parent_axes={'A':{'long':np.array([1.,0.,0.])}});r['connections']={}
    s,c=service_for(r,95);c['StepNum']=0
    q=joint.search(r,s,c,p,max_trials=4);return r,q


def test_pair_stored_no_solver_and_common_scale(study,monkeypatch):
    r,q=study;before=r['rows'].copy(deep=True)
    def forbidden(*args,**kwargs):raise AssertionError('solver called in display')
    monkeypatch.setattr(a,'evaluate',forbidden)
    t=next(t for t in q['trials'][1:] if t['uls'])
    figs,table=comparison(r,q,t['trial'],view='Bottom longitudinal')
    assert len(figs)==2 and len(table)==4
    assert figs[0].layout.meta['shared_maximum']==figs[1].layout.meta['shared_maximum']
    assert figs[1].layout.meta['field_only'] and figs[1].layout.meta['trial']==t['trial']
    assert figs[1].layout.meta['native_peak']==pytest.approx(t['uls']['comparison_field']['Bottom longitudinal D/C'].max())
    pd.testing.assert_frame_equal(before,r['rows'])

@pytest.mark.parametrize('fault',['stale','incomplete','wrongindex','missing'])
def test_pair_fails_closed(study,fault):
    r,q=study;t=next(t for t in q['trials'][1:] if t['uls'])
    if fault=='stale':q['source_fingerprint']='other'
    elif fault=='incomplete':q['complete_coverage']=False
    elif fault=='wrongindex':t['uls']['comparison_field']=t['uls']['comparison_field'].iloc[::-1]
    else:t['uls'].pop('comparison_field')
    with pytest.raises(ValueError):comparison(r,q,t['trial'])
