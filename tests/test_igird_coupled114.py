import os,json,math
from pathlib import Path
import pytest
from concrete_pmm_pro.serviceability import igird_coupled114 as c
from concrete_pmm_pro.ui import igird_coupled114 as ui

@pytest.mark.parametrize('stress,comp,tens,expected',[(4.,20.,2.,2.),(-10.,20.,2.,.5),(0.,20.,0.,0.),(1.,20.,0.,math.inf)])
def test_stress_ratio(stress,comp,tens,expected):
    assert c.stress_ratio(stress,comp,tens)==expected

def test_invalid_limit():
    with pytest.raises(ValueError):c.stress_ratio(1.,-1.,2.)

@pytest.mark.parametrize("member_suffix",["Left Exterior Girder","Interior Girder 3"])
def test_actual_joint(monkeypatch,member_suffix):
    from test_igird_modelsync109 import real_state
    from concrete_pmm_pro.ui import analysis_page as ap,igird_sls53_results as native
    import pandas as pd
    s=real_state();monkeypatch.setattr(ap.st,'session_state',s)
    from concrete_pmm_pro.io import girder_sls_import as imp
    member=next(m for m in imp.members(s[imp.BANK_KEY]) if m.endswith(member_suffix))
    imp.activate_member(s,member,save_previous=False)
    result=native.calculate();sig=native.fingerprint(s);before=s['girder_strand_layout_table'].copy(deep=True)
    out=ui.calculate(result)['study'];cs=out['candidates'];base=next(v for v in cs if v['baseline'])
    assert native.current(s) is result and native.fingerprint(s)==sig
    pd.testing.assert_frame_equal(before,s['girder_strand_layout_table'])
    assert len(cs)==33 and out['stations']>=100
    assert all(0<v['a_m']<=.55+1e-9 for v in cs)
    assert all(v['status'] in ('CONDITIONAL REVIEW','SCREEN EXCEEDS') for v in cs)
    assert base['service']['dc']==pytest.approx(result['stages']['Service stage']['summary']['Utilization'])
    assert base['service']['points']==696
    assert any(v['changes']==2 for v in cs)
    assert all(v['delta_m']<=0 for v in cs)
    assert any('0.20L' in reason for reason in out['excluded'])
    assert cs[0]['release_lift_fc_target_mpa']<=base['release_lift_fc_target_mpa']
    assert all(v['status']!='PASS' for v in cs)
    assert all(v['checks'][c.opt.STAGES[1]]['unverified_tension_stations']>0 for v in cs)
    # Reject missing source-fiber and embedded prestress without mutation.
    from copy import deepcopy
    m=c.StationModel(s,result['span_m']); bad=deepcopy(result)
    case=next(iter(bad['stages']['Service stage']['cases'].values()))
    case['split']=case['split'].iloc[:-1]
    with pytest.raises(ValueError,match='split is incomplete'):c.service_screen(bad,m,m)
    bad=deepcopy(result);case=next(iter(bad['stages']['Service stage']['cases'].values()))
    case['raw']['SLS force content']='total_with_prestress'
    with pytest.raises(ValueError,match='excluding prestress'):c.service_screen(bad,m,m)
    assert all(v['checks'][c.opt.STAGES[0]]==base['checks'][c.opt.STAGES[0]] for v in cs if v['delta_m']==0.)
    assert all(v['service']==base['service'] for v in cs if v['delta_m']==0.)
    if os.environ.get('CSP114_EVIDENCE'):Path(os.environ['CSP114_EVIDENCE']+'_'+member_suffix.replace(' ','_')+'.json').write_text(json.dumps(out,indent=2,allow_nan=False))
    print('BEST',cs[0]);print('BASE',base)
    before_sig=ui.signature(s,result);s['igird_longitudinal_development_settings']={'continuous_full_span_confirmed':False}
    assert ui.signature(s,result)!=before_sig
