import math
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import slab_integrated122 as e, slab_code127 as d
from test_slab_design66 import example
from test_slab_integrated122 import service_for


def study(m=5,service_m=95,max_trials=8,target=1.):
    r,p=example(m=m,spacing=150);s,c=service_for(r,service_m)
    return e.search(r,s,c,p,max_trials=max_trials,target=target)


def test_service_stress_diagnosis_uses_independent_component_governors():
    q=study();t=d.diagnose(q)
    row=t.loc[t.Check.eq('Service steel stress')].iloc[0]
    assert row.Finding=='Preview FAIL' and '0.60fy' in row['Conditions / limitations']
    assert row['Code basis']=='5.6.7' and 'S1' in row.Source
    assert row['Tested alternative'].startswith('Trial') and row['Alternative D/C']<=1
    assert q['trials'][0]['service_components']['Stress D/C']['Stress D/C']==row['D/C']
    assert len(q['trials'][0]['service_components'])<=4


def test_source_blocked_withholds_tested_alternatives():
    q=study();q['complete_coverage']=False;t=d.diagnose(q)
    assert t.iloc[0].Finding=='SOURCE BLOCKED'
    assert t['Tested alternative'].eq('—').all()


def test_minimum_upper_bound_review_not_fail():
    q=study(max_trials=1);u=q['trials'][0]['uls']['summary'];mask=u.Check.eq('Flexural minimum · longitudinal')
    u.loc[mask,'Status']='REVIEW';u.loc[mask,'Max D/C']=float('nan')
    row=d.diagnose(q).loc[lambda x:x.Check.eq('Flexural minimum · longitudinal')].iloc[0]
    assert row.Finding=='REVIEW REQUIRED' and row['Tested alternative']=='—' and 'gamma3' in row['Conditions / limitations']


def test_shear_requires_new_forces_if_geometry_changes():
    q=study(max_trials=1);u=q['trials'][0]['uls']['summary'];mask=u.Check.eq('Shear · transverse')
    u.loc[mask,'Status']='FAIL';u.loc[mask,'Max D/C']=1.2
    row=d.diagnose(q).loc[lambda x:x.Check.eq('Shear · transverse')].iloc[0]
    assert row.Finding=='Preview FAIL' and 'no automatic dv shift' in row['Conditions / limitations'] and 'refreshed' in row['Conditions / limitations']


def test_service_components_distinct_and_inf_preserved():
    f=pd.DataFrame({'Mat':['a','b'],'Joint':['1','2'],'Stress D/C':[1.1,.7],'Crack spacing D/C':[.8,float('inf')]})
    q=d.service_evidence(f)
    assert q['Stress D/C']['Joint']=='1' and q['Crack spacing D/C']['Joint']=='2'
    assert math.isinf(q['Crack spacing D/C']['Crack spacing D/C'])


def test_invalid_or_old_study_and_read_only(monkeypatch):
    q=study();expected=d.diagnose(q);before=q['trials'][0]['uls_dc']
    monkeypatch.setattr(e,'_trial',lambda *a,**k:pytest.fail('Unexpected solver'))
    pd.testing.assert_frame_equal(d.diagnose(q),expected)
    assert q['trials'][0]['uls_dc']==before
    assert d.diagnose(dict(q,version='old')).empty
    assert d.diagnose(q,999).empty


def test_optional_target_and_invalid_candidate():
    q=study(m=100,service_m=2,max_trials=5,target=.8)
    assert d.diagnose(q).Finding.eq('TARGET NOT MET').any()
    for t in q['trials'][1:]:t['sls_dc']=float('nan')
    assert d.diagnose(q)['Tested alternative'].eq('—').all()


def test_review_governor_not_claimed_as_review_witness():
    q=study(max_trials=1);u=q['trials'][0]['uls']['summary'];mask=u.Check.eq('Flexural minimum · longitudinal')
    u.loc[mask,'Status']='REVIEW';u.loc[mask,'Max D/C']=.7;u.loc[mask,'Case']='Known numeric case'
    row=d.diagnose(q).loc[lambda x:x.Check.eq('Flexural minimum · longitudinal')].iloc[0]
    assert row.Source.startswith('Known numeric governor (not review witness)')


def test_rejected_clear_spacing_has_code_action():
    q=study(max_trials=1);q['trials'][0].update(status='UNAVAILABLE',reason='Minimum clear bar spacing fails',eligible=False,uls=None,service_components={})
    row=d.diagnose(q).loc[lambda x:x.Check.eq('Trial clear spacing')].iloc[0]
    assert row.Finding=='Preview FAIL' and row['Code basis']=='5.10.3.1.1' and row['Tested alternative']=='—'
