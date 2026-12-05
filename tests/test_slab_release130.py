"""Release verification: report/Analysis parity and unavailable zone aggregation."""
from io import BytesIO
import numpy as np
import pytest
from PIL import Image
from docx import Document
from concrete_pmm_pro.analysis import slab_integrated122 as e, slab_optimize119 as z, slab_detailopt129 as b, slab_review68
from concrete_pmm_pro.reporting import slab_report123 as rep
from test_slab_integrated122 import service_for
from test_slab_optimize119 import model
from test_slab_report123 import evidence

@pytest.mark.parametrize('bad',[float('nan'),float('inf'),-1.])
def test_invalid_zone_never_shortlisted(monkeypatch,bad):
    r,p=model();s,c=service_for(r,2.);q=z.search(r,p,min_length=3,max_zones=3)
    orig=e.c.evaluate
    def invalid(*args,**kw):
        x=orig(*args,**kw);x['max_dc']=bad;return x
    monkeypatch.setattr(e.c,'evaluate',invalid)
    result=e.check_zoning(r,s,c,p,q)
    assert not result['eligible'] and not result['full_deck_acceptance']
    assert np.isnan(result['sls_dc'])


def test_report_matches_construction_shortlist(evidence,monkeypatch):
    r,s=evidence;service,c=service_for(r,2.);c['StepNum']=0
    q=e.search(r,service,c,{},max_trials=3,construction=b.DEFAULT)
    s={**s,'study':q,'signature':s['signature']+(b.DEFAULT,)}
    expected=b.compare(r,q,preferences=b.DEFAULT)
    assert not expected.empty
    def forbidden(*args,**kw):raise AssertionError('Report called solver')
    monkeypatch.setattr(e,'search',forbidden);monkeypatch.setattr(e.a,'evaluate',forbidden);monkeypatch.setattr(e.c,'evaluate',forbidden)
    out=BytesIO();Image.new('RGB',(120,40),'white').save(out,format='PNG')
    doc=Document(BytesIO(rep.build(r,s,renderer=lambda f:out.getvalue())))
    body=' '.join(p.text for p in doc.paragraphs)
    assert 'Construction preferences' in body and f"{int(expected['Preferences met'].sum())} of {len(expected)}" in body
    for _,v in expected.loc[expected.Decision.str.contains('Least nominal steel|Simple grid')].iterrows():
        assert any(row.cells[0].text==v.Alternative and row.cells[2].text==rep.fmt(v['Steel (kg/m²)'],2) and row.cells[3].text==rep.fmt(v['ULS D/C']) and row.cells[4].text==rep.fmt(v['SLS D/C']) for t in doc.tables for row in t.rows if len(row.cells)==5)
    with pytest.raises(ValueError,match='Stale integrated evidence'):
        rep.build(r,{**s,'signature':s['signature'][:-1]+((125,2,2),)},renderer=lambda f:out.getvalue())
    monkeypatch.setattr(slab_review68,'current',lambda state:r)
    assert rep.current({rep.KEY:s})==(r,s)
    assert rep.current({rep.KEY:{**s,'study':{**q,'source_fingerprint':'stale'}}}) is None
