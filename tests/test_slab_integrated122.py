from copy import deepcopy
import numpy as np
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import slab_integrated122 as e, slab_optimize119 as z
from concrete_pmm_pro.analysis.slab_connections59 import INCLUDED
from test_slab_design66 import example
from test_slab_optimize119 import model


def service_for(r,m=95.):
    s=r['rows'].copy();s['Area']='A';s['OutputCase']='S1';s['StepType']='Static';s['Mx']=m;s['My']=0.;s['Nxy']=s['Mxy']=0.
    cov=pd.DataFrame([{'OutputCase':'S1','StepType':'Static','Expected corners':len(s),'Present corners':len(s),'Missing corners':0}]);return s,cov


def test_service_driven_layout_when_uls_already_passes():
    r,p=example(m=5,spacing=150);s,cov=service_for(r);before=s.copy(deep=True);old=r['rows'].copy(deep=True)
    q=e.search(r,s,cov,p,max_trials=8)
    base=q['trials'][0];assert base['uls_dc']<1 and base['sls_dc']>1
    assert any(v['eligible'] and v['label'].startswith('Service-driven') for v in q['trials'])
    assert q['ranked'][0]['eligible'] and q['ranked'][0]['status']=='REVIEW REQUIRED'
    assert all(v['service_rows']==len(s) for v in q['trials'] if v['eligible'])
    assert q['ranked'][0]['ld_mm'] and not q['full_deck_acceptance']
    pd.testing.assert_frame_equal(s,before);pd.testing.assert_frame_equal(r['rows'],old)


@pytest.mark.parametrize('kind',['missing','duplicate','excluded','incomplete','count','case'])
def test_incomplete_never_shortlisted(kind):
    r,p=example(m=1,spacing=150);s,cov=service_for(r,2.)
    if kind=='missing':cov['Missing corners']=1
    if kind=='duplicate':s.loc[s.index[1],'Joint']=s.iloc[0].Joint
    if kind=='excluded':r['rows'].loc[0,INCLUDED]=False
    if kind=='incomplete':r['incomplete']=True
    if kind=='count':cov['Present corners']+=1
    if kind=='case':cov['OutputCase']='other'
    q=e.search(r,s,cov,p,max_trials=2);assert not q['complete_coverage'];assert not any(v['eligible'] for v in q['trials'])


def test_service_zone_core_no_extension_credit_and_unassigned_rows():
    r,p=model();s,cov=service_for(r,2.);study=z.search(r,p,min_length=3,max_zones=3)
    q=e.check_zoning(r,s,cov,p,study);assert q['service_covered']==len(s) and not q['full_deck_acceptance']
    assert q['checks']['Service records'].sum()==len(s)
    s.loc[s.AreaElem=='0','Mx']=1000.
    bad=e.check_zoning(r,s,cov,p,study);assert bad['status']=='Preview FAIL' and not bad['eligible']
    s.loc[s.index[0],'AreaElem']='unknown'
    with pytest.raises(ValueError,match='Unassigned'):e.check_zoning(r,s,cov,p,study)


def test_target_stricter_and_runtime_only():
    from concrete_pmm_pro.ui.slab_integrated122 import KEY
    from concrete_pmm_pro.io.project_io import project_from_session_state,project_to_json,project_from_json,apply_project_to_session_state
    from test_slab_shell56 import model_state
    r,p=example(m=1,spacing=150);s,cov=service_for(r,90.)
    q=e.search(r,s,cov,p,target=.5,max_trials=1);assert not q['trials'][0]['eligible']
    state=model_state();state[KEY]={'fake':1};txt=project_to_json(project_from_session_state(state));assert KEY not in txt
    apply_project_to_session_state(project_from_json(txt),state);assert KEY not in state


def test_step_metadata_and_corner_identity_not_just_count():
    r,p=example(m=1,spacing=150);s,cov=service_for(r,2.)
    s['StepNum']=0
    assert not e.coverage_complete(s,cov)
    cov['StepNum']=0
    assert e.coverage_complete(s,cov)
    t=s.copy();t['StepNum']=1;t.loc[t.index[0],'Joint']='changed'
    cov2=cov.copy();cov2['StepNum']=1
    assert not e.coverage_complete(pd.concat([s,t],ignore_index=True),pd.concat([cov,cov2],ignore_index=True))
