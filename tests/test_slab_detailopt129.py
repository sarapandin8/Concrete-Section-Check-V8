from copy import deepcopy
import math
import numpy as np
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import slab_detailopt129 as b, slab_integrated122 as e, slab_advisor118 as a
from test_slab_design66 import example
from test_slab_integrated122 import service_for
from test_slab_optimize119 import model


def test_preference_metrics_are_not_code_status():
    assert b.metrics([16]*4,[150,75,150,150],b.DEFAULT)==(1,2,75.,'Spacing below 100 mm')
    assert b.metrics([16,20,25,28],[100,125,150,175],b.DEFAULT)[3]=='More than 2 bar sizes; More than 2 spacing types'
    assert b.metrics([16,20,16,16],[150]*4,b.DEFAULT)[3]==''

@pytest.mark.parametrize('bad',[(99,2,2),(100,0,2),(100,2,5),(),(100,2)])
def test_invalid_preferences(bad):
    with pytest.raises(ValueError):b.validate(bad)


def test_seeds_are_rechecked_and_bounded():
    r,p=example(m=100,spacing=150);r['fingerprint']='QA129';s,c=service_for(r,90.)
    before=r['rows'].copy(deep=True);q=e.search(r,s,c,p,target=.95,construction=(100,2,2),max_trials=12)
    assert q['construction']==(100,2,2) and len(q['trials'])<=12
    seeds=[v for v in q['trials'] if v['label']=='Construction preference seed']
    assert seeds
    for v in seeds:
        st=v['steel'];assert not b.metrics(st.diameter,st.spacing,q['construction'])[3]
        if v['eligible']:assert v['uls'] and v['service_rows']==len(s) and max(v['uls_dc'],v['sls_dc'])<=.95+1e-10
    assert len({a.key(v['steel']) for v in q['trials']})==len(q['trials'])
    pd.testing.assert_frame_equal(r['rows'],before)
    np.testing.assert_array_equal(r['steel'].spacing,[150]*4)


def test_compare_read_only_and_geometry_guard(monkeypatch):
    r,p=model();r['fingerprint']='QA129';s,c=service_for(r,2.)
    q=e.search(r,s,c,p,max_trials=6,construction=(100,2,2));assert q['complete_coverage']
    def forbidden(*args,**kw):raise AssertionError('solver called from comparison')
    monkeypatch.setattr(a,'evaluate',forbidden)
    t=b.compare(r,q,preferences=(100,2,2));assert not t.empty
    assert t.Status.eq('REVIEW REQUIRED').all()
    assert np.allclose(t['Nominal kg'],t['Steel (kg/m²)']*24)
    r['geometry'].elements['1'][:,1]*=.5
    assert b.compare(r,q)['Nominal kg'].isna().all()
    assert b.compare(r,dict(q,source_fingerprint='stale')).empty
    assert b.compare(r,dict(q,complete_coverage=False)).empty
    for v in q['trials']:v['sls_dc']=math.nan
    assert b.compare(r,q).empty


def test_zoned_extension_mass_and_actual_grid():
    from concrete_pmm_pro.analysis import slab_optimize119 as z, slab_design66 as design
    r,p=model();r['fingerprint']='QA129';s,c=service_for(r,2.)
    q=e.search(r,s,c,p,max_trials=4)
    zones={'target':1.,'zones':[], 'uniform_mass':1000.,'zoned_mass':900.}
    for i in range(3):
        ps=r['steel'].spacing.copy()
        if i==1:ps[1]=100
        zones['zones'].append({'start':4.*i,'end':4.*(i+1),'elements':{str(i)},'steel':design.with_spacing(r['steel'],ps)})
    zz=e.check_zoning(r,s,c,p,zones);assert zz['eligible']
    t=b.compare(r,q,zz);v=t[t.Alternative=='Continuous + supplemental'].iloc[0]
    assert v['Nominal kg']==pytest.approx(zz['detail']['detail_mass'])
    assert v['Supplemental kg incl. extensions']==pytest.approx(zz['detail']['extra_mass'])
    assert v['Min spacing (mm)']==75 and not v['Preferences met']
    assert 'Continuous + supplemental' not in b.compare(r,q,dict(zz,eligible=False)).Alternative.tolist()


def test_report_preference_signature(monkeypatch):
    from concrete_pmm_pro.reporting import slab_report123 as rep
    from concrete_pmm_pro.analysis import slab_review68
    r,p=example(m=5,spacing=150);r['fingerprint']='QA129';s,c=service_for(r,2.)
    q=e.search(r,s,c,p,max_trials=1,construction=b.DEFAULT)
    sig=(e.VERSION,r['fingerprint'],'a'*64,2,True,1.,None,(),b.DEFAULT)
    saved={'signature':sig,'study':q,'zone':None}
    monkeypatch.setattr(slab_review68,'current',lambda state:r)
    assert rep.current({rep.KEY:saved})==(r,saved)
    assert rep.current({rep.KEY:dict(saved,signature=sig[:-1]+((125,2,2),))}) is None
