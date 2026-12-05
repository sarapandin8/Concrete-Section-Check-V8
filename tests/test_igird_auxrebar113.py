import os,json,math
from pathlib import Path
import pytest
from shapely.geometry import box,Polygon
from concrete_pmm_pro.serviceability import igird_auxrebar113 as a
from concrete_pmm_pro.core.models import Rebar

@pytest.mark.parametrize('top,bottom,expected',[(4,-4,600000),(4,0,1200000),(4,2,1800000),(-4,4,600000),(-1,-2,0)])
def test_rect_integral(top,bottom,expected):
    _,f,_=a.tensile_zone(box(0,0,600,1000),top,bottom)
    assert f==pytest.approx(expected)

def test_hole_integral():
    p=Polygon([(0,0),(600,0),(600,1000),(0,1000)], [[(200,500),(400,500),(400,900),(200,900)]])
    _,f,_=a.tensile_zone(p,4,-4)
    assert f==pytest.approx(600000-80000*1.6)

def test_ksi_units_and_caps():
    l=a.limits(36)
    assert l['bonded_mpa']==pytest.approx(.24*math.sqrt(36/a.KSI)*a.KSI)
    assert l['no_aux_mpa']==pytest.approx(.2*a.KSI)
    assert l['compression_mpa']==pytest.approx(23.4)
    assert a.required_fc(4.2448020115,20.3171)>45

def test_bar_credit_and_full_force():
    bars=[(Rebar(x_mm=100,y_mm=900,diameter_mm=20,label='top'),195.),(Rebar(x_mm=100,y_mm=100,diameter_mm=20,label='bottom'),195.)]
    r=a.station(box(0,0,600,1000),4,-4,bars,False)
    assert r['bar_count']==1 and r['labels']=='top'
    assert r['area_required_mm2']==pytest.approx(600000/195)
    assert r['verified_resistance_kN']==0 and r['potential_resistance_kN']>0
    r=a.station(box(0,0,600,1000),4,-4,bars,True)
    assert r['verified_resistance_kN']==r['potential_resistance_kN']

def test_development_credit_no_inference():
    s={a.FLEX:{'bars_continuous_confirmed':True,'left_bar_anchored':True,'right_bar_anchored':True,'bar_ld_mm':600},'igird_longitudinal_development_settings':{'continuous_full_span_confirmed':True,'left_end_anchored_confirmed':False,'right_end_anchored_confirmed':False}}
    assert not a.development_credit(s,25,25)
    assert a.development_credit(s,12.5,25)
    s[a.FLEX]['bar_ld_mm']=0
    assert not a.development_credit(s,12.5,25)

def test_actual_model_no_mutation(monkeypatch):
    from test_igird_modelsync109 import real_state
    from concrete_pmm_pro.ui import analysis_page as ap, igird_sls53_results as native, igird_auxrebar113 as ui
    s=real_state();monkeypatch.setattr(ap.st,'session_state',s)
    result=native.calculate();sig=native.fingerprint(s)
    out=ui.calculate(result)
    assert native.current(s) is result and native.fingerprint(s)==sig
    assert len(out['summaries'])==3 and len(out['rows'])==135
    assert all(not r['recorded_development_sufficient'] for r in out['summaries'])
    assert out['summaries'][1]['conditional_dc']>1
    assert all(r['status']!='PASS' for r in out['summaries'])
    if os.environ.get('CSP113_EVIDENCE'):Path(os.environ['CSP113_EVIDENCE']).write_text(json.dumps(out,indent=2,allow_nan=False))
    print(out['summaries'])
