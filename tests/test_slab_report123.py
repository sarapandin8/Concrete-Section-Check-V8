from copy import deepcopy
from io import BytesIO
import hashlib
import numpy as np
import pytest
from PIL import Image
from docx import Document
from types import SimpleNamespace
from concrete_pmm_pro.reporting import slab_report123 as r
from concrete_pmm_pro.analysis import slab_integrated122 as joint, slab_advisor118 as a, slab_shell56 as field, slab_crack121 as crack, slab_review68
from test_slab_integrated122 import service_for
from test_slab_design66 import example

@pytest.fixture
def evidence():
    x,p=example(m=5,spacing=150);x['fingerprint']='test123'
    # The small example has a single element; attach its native square for the figure route.
    eid=x['rows'].AreaElem.iloc[0];x['geometry']=SimpleNamespace(elements={eid:np.array([[0.,0.],[1.,0.],[1.,1.],[0.,1.]])},parent_axes={'A':{'long':np.array([1.,0.,0.])}});x['connections']={}
    x['rows']=x['rows'].assign(Area='A',StepNum=0)
    s,c=service_for(x,95);c['StepNum']=0
    q=joint.search(x,s,c,p,max_trials=3)
    saved={'signature':(joint.VERSION,x['fingerprint'],'a'*64,2,True,1.,None,()),'study':q,'zone':None,'service_filename':'Service.xlsx'}
    return x,saved


def test_baseline_field_captured_and_others_not(evidence):
    x,s=evidence;t=s['study']['trials'];assert 'stored_field' in t[0]['uls']
    assert list(t[0]['uls']['stored_field'].index)==list(x['rows'].index)
    assert all('stored_field' not in v['uls'] for v in t[1:] if v['uls'])


def test_current_fails_closed(evidence,monkeypatch):
    x,s=evidence;monkeypatch.setattr(slab_review68,'current',lambda state:x)
    state={r.KEY:s};assert r.current(state)==(x,s)
    for idx,v in ((1,'stale'),(2,None),(4,False),(5,.9)):
        t={**s,'signature':tuple(v if i==idx else val for i,val in enumerate(s['signature']))}
        assert r.current({r.KEY:t}) is None
    monkeypatch.setattr(slab_review68,'current',lambda state:None);assert r.current(state) is None


def test_export_never_calls_solver(evidence,monkeypatch):
    x,s=evidence
    def forbidden(*a,**k):raise AssertionError('Report invoked solver')
    for module,name in [(joint,'search'),(a,'evaluate'),(field,'section_check'),(crack,'evaluate')]:monkeypatch.setattr(module,name,forbidden)
    png=BytesIO();Image.new('RGB',(120,40),'white').save(png,format='PNG');figs=[]
    def render(fig):figs.append(fig);return png.getvalue()
    data=r.build(x,s,renderer=render);d=Document(BytesIO(data));text=' '.join(p.text for p in d.paragraphs)
    assert len(figs)==5 and len(d.inline_shapes)==5 and 'REVIEW REQUIRED' in text and 'No current integrated zone comparison' in text
    assert 'Service.xlsx' in text and 'a'*64 in text
    with pytest.raises(ValueError,match='figure unavailable'):r.build(x,s,renderer=lambda fig:None)
    s['study']['trials'][0]['uls'].pop('stored_field')
    with pytest.raises(ValueError,match='field missing'):r.build(x,s,renderer=render)


def test_artifact_currency_and_main_report_exclusion(evidence):
    from concrete_pmm_pro.reporting.workflow_reports import input_snapshot,stored_sources
    x,s=evidence;before=r.artifact_signature(x,s,'Project');s['study']['trials'][0]['sls_dc']+=.01
    assert r.artifact_signature(x,s,'Project')!=before
    assert r.artifact_signature(x,s,'Project2')!=r.artifact_signature(x,s,'Project')
    st={r.ARTIFACT:{'bytes':b'word'}}
    assert r.ARTIFACT not in stored_sources(st) and r.ARTIFACT not in input_snapshot(st)


def test_runtime_word_not_saved_or_restored():
    from concrete_pmm_pro.io.project_io import project_from_session_state,project_to_json,project_from_json,apply_project_to_session_state
    from test_slab_shell56 import model_state
    state=model_state();state[r.ARTIFACT]={'bytes':b'word'}
    txt=project_to_json(project_from_session_state(state));assert r.ARTIFACT not in txt
    apply_project_to_session_state(project_from_json(txt),state);assert r.ARTIFACT not in state
