import numpy as np
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import slab_integrated122 as e, slab_decision126 as d
from test_slab_design66 import example
from test_slab_integrated122 import service_for


def test_joint_target_seed_when_baseline_strength_within_code_but_target_not_met():
    r,p=example(m=100,spacing=150);s,c=service_for(r,2.)
    q=e.search(r,s,c,p,target=.8,max_trials=5)
    base=q['trials'][0]
    assert base['uls_dc']<=1 and base['uls_dc']>.8
    assert base['sls_dc']<.8
    assert any(x['label'].startswith('Joint target') for x in q['trials'])
    for x in q['trials']:
        if x['eligible']:assert max(x['uls_dc'],x['sls_dc'])<=.8+1e-10
    np.testing.assert_array_equal(r['steel'].spacing,[150]*4)


def test_decision_distinct_preferences_and_no_fabricated_pass():
    r,p=example(m=5,spacing=150);s,c=service_for(r,2.)
    q=e.search(r,s,c,p,max_trials=1);base=q['trials'][0];assert base['eligible']
    q['trials']=[dict(base,trial=0,mass_kg_m2=40.,changed_mats=2,uls_dc=.9,sls_dc=.6),
                 dict(base,trial=1,mass_kg_m2=41.,changed_mats=0,uls_dc=.8,sls_dc=.9),
                 dict(base,trial=2,mass_kg_m2=45.,changed_mats=3,uls_dc=.6,sls_dc=.7),
                 dict(base,trial=3,mass_kg_m2=1.,changed_mats=0,uls_dc=.1,sls_dc=.1,eligible=False)]
    t=d.options(q);assert t.Trial.tolist()==[0,1,2];assert t.Status.eq('REVIEW REQUIRED').all()
    assert t['Controlling known limit state'].tolist()==['ULS','SLS','SLS']
    q['trials']=q['trials'][:1];t=d.options(q);assert len(t)==1 and 'Greater reserve' in t.Preference.iloc[0]


@pytest.mark.parametrize('bad',[float('nan'),float('inf'),-1.,1.1])
def test_invalid_utilization_never_shortlisted(bad):
    r,p=example(m=1,spacing=150);s,c=service_for(r,2.)
    q=e.search(r,s,c,p,max_trials=1);q['trials'][0]['sls_dc']=bad
    assert d.options(q).empty


def test_source_and_version_guards():
    r,p=example(m=1,spacing=150);s,c=service_for(r,2.)
    q=e.search(r,s,c,p,max_trials=1);assert not d.options(q).empty
    assert d.options(dict(q,complete_coverage=False)).empty
    assert d.options(dict(q,version='old')).empty


def test_trial_nonfinite_service_is_unavailable(monkeypatch):
    r,p=example(m=1,spacing=150);s,c=service_for(r,2.)
    real=e.c.evaluate
    def nonfinite(*args,**kw):
        v=real(*args,**kw);v['max_dc']=float('nan');return v
    monkeypatch.setattr(e.c,'evaluate',nonfinite)
    q=e.search(r,s,c,p,max_trials=1)
    assert q['trials'][0]['status']=='UNAVAILABLE' and not q['trials'][0]['eligible']
