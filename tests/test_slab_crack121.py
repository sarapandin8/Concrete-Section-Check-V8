from copy import deepcopy
import math
import numpy as np
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import slab_crack121 as c, slab_advisor118 as a
from concrete_pmm_pro.io import slab_shell_import as imp
from test_slab_shell55 import fixtures,upload
from test_slab_design66 import example
from test_slab_shell56 import model_state


def make_service(*, missing=False, wrong=False, duplicate=False):
    data=fixtures();template=data['forces'][0];rows=[]
    for area,elem,js in [(1,'1-1',['~1','2','3','4']),(2,'2-1',['A','B','C','D'])]:
        for j in js:
            for step,m in [('Max',50.),('Min',-40.)]:
                if missing and j=='4':continue
                rows.append(dict(template,Area=area,AreaElem=elem,Joint=j,OutputCase='S1A',StepType=step,**dict(zip(imp.FORCES,[0,0,0,m,0,0,0,0]))))
    if duplicate:rows.append(dict(rows[0]))
    if wrong:rows[0]['Joint']='unknown'
    data['forces']=rows
    return upload(data,omitted=[s.key for s in imp.SPECS if s.key!='forces'],extras=False)


def test_service_import_same_geometry_separate_forces_and_all_corners():
    p=model_state()[imp.BANK_KEY];old=p.tables['forces'].copy(deep=True);f=make_service()
    r,coverage=c.service_rows(p,f.getvalue(),f.name)
    assert len(r)==16 and set(r.OutputCase)=={'S1A'}
    assert (coverage['Missing corners']==0).all()
    assert sorted(r['Thickness (mm)'].unique())==[200.,350.]
    assert set(r.Mx)=={50.,-40.}
    pd.testing.assert_frame_equal(p.tables['forces'],old)


@pytest.mark.parametrize('option',['wrong','duplicate'])
def test_invalid_native_records_blocked(option):
    p=model_state()[imp.BANK_KEY];f=make_service(**{option:True})
    with pytest.raises(ValueError,match='Service import blocked'):c.service_rows(p,f.getvalue(),f.name)


def test_incomplete_and_same_file_guard():
    src=upload();p=model_state()[imp.BANK_KEY];f=make_service(missing=True)
    r,cov=c.service_rows(p,f.getvalue(),f.name);assert (cov['Missing corners']==1).all()
    with pytest.raises(ValueError,match='Same file'):c.service_rows(imp.parse_files([src]),src.getvalue(),src.name)
    q=c.evaluate(r,example()[0]['steel'],{},coverage=cov);assert q['missing_coverage'] and q['status']!='PASS'


def test_repackaged_uls_blocked():
    p=imp.parse_files([upload()]);f=upload(omitted=[s.key for s in imp.SPECS if s.key!='forces'],extras=False)
    with pytest.raises(ValueError,match='identical'):c.service_rows(p,f.getvalue(),f.name)


def test_pure_bending_against_transformed_section_hand_solution():
    r,p=example(spacing=150);s=r['steel'];h=350.;ec,fr=c.elastic_constants(s.fc);nt=c.ES/ec
    # top compression; compression steel lies inside NA (verify below).
    from scipy.optimize import brentq
    As1,As2=s.area[:2];dp=s.centre[0];d=h-s.centre[1]
    # Transformed first moment, with displaced concrete at compression bar.
    def eq(x):return 1000*x*x/2+(nt-(1 if x>dp else 0))*As1*(x-dp)+nt*As2*(x-d)
    x=brentq(eq,1,d)
    I=1000*x**3/3+(nt-(1 if x>dp else 0))*As1*(x-dp)**2+nt*As2*(d-x)**2
    expected=nt*90e6*(d-x)/I
    fs,res,cs=c.strip(h,0,90,s,0,1,ec)
    assert fs[1]==pytest.approx(expected,rel=1e-9) and res<1e-9
    reverse,_,_=c.strip(h,0,-90,s,0,1,ec);assert reverse[0]==pytest.approx(expected,rel=1e-9)


def test_axial_tension_exact_and_combined_increases_stress():
    r,p=example(spacing=150);s=r['steel'];ec,_=c.elastic_constants(s.fc)
    f,_,_=c.strip(350,1000,0,s,0,1,ec)
    np.testing.assert_allclose(f,1000000/s.area[:2].sum(),rtol=1e-9)
    a1,_,_=c.strip(350,0,80,s,0,1,ec);a2,_,_=c.strip(350,100,80,s,0,1,ec)
    assert a2[1]>a1[1]


def test_crack_equation_units_and_exposure_and_no_stress_clamp():
    r,p=example(m=160,spacing=150);s=r['steel'];q=c.evaluate(r['rows'],s,p,exposure=2)
    x=q['rows'].query("Mat == 'Bottom longitudinal'").iloc[0]
    assert x['Crack spacing required'] and x['fss (MPa)']>0.6*s.fy[1]
    assert x['Stress D/C']>1 and x.Status=='Preview FAIL'
    assert x['Crack spacing max (mm)']==pytest.approx(700*c.KSI*c.INCH*.75/(x.beta_s*x['fss (MPa)'])-2*x['dc (mm)'])
    x1=c.evaluate(r['rows'],s,p,exposure=1)['rows'].query("Mat == 'Bottom longitudinal'").iloc[0]
    assert x1['Crack spacing max (mm)']>x['Crack spacing max (mm)']


def test_uncracked_and_cross_action_not_certified_and_candidate_recheck():
    r,p=example(m=0,spacing=150);q=c.evaluate(r['rows'],r['steel'],p)
    assert not q['rows']['Crack spacing required'].any() and q['status']=='REVIEW REQUIRED'
    r['rows']['Mxy']=50; q=c.evaluate(r['rows'],r['steel'],p)
    assert q['rows']['Cross action review'].all() and not q['rows'].Status.eq('Preview PASS').any()
    r,p=example(m=95,spacing=150);before=r['rows'].copy(deep=True)
    new=a.candidate_steel(r['steel'],[16]*4,[150,100,150,150]);z=c.compare(r,r['rows'],None,p,candidates=[('test',new,.95)])
    assert z[1]['result']['max_dc']<z[0]['result']['max_dc']
    assert not z[1]['result']['full_deck_acceptance']
    pd.testing.assert_frame_equal(before,r['rows'])


def test_runtime_only_and_chart():
    from concrete_pmm_pro.ui.slab_crack121 import KEY
    from concrete_pmm_pro.visualization.slab_crack121 import figure
    from concrete_pmm_pro.io.project_io import project_from_session_state,project_to_json,project_from_json,apply_project_to_session_state
    from test_slab_shell56 import model_state
    r,p=example(m=90,spacing=150);q=c.evaluate(r['rows'],r['steel'],p);f=figure(q)
    assert f.layout.meta['source_values'] and len(f.data[0].y)==4
    state=model_state();state[KEY]={'fake':1};txt=project_to_json(project_from_session_state(state));assert KEY not in txt
    apply_project_to_session_state(project_from_json(txt),state);assert KEY not in state
