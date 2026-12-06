import os,json,math
from pathlib import Path
import pytest
import pandas as pd
from concrete_pmm_pro.serviceability import igird_mastergrid115 as grid,igird_stageopt112 as opt
from concrete_pmm_pro.ui import igird_strengthfirst115 as ui,analysis_page as ap,igird_sls53_results as native,prestress_page as p
from test_igird_modelsync109 import real_state


def test_mastergrid_actual_and_pending_roundtrip(monkeypatch):
    from concrete_pmm_pro.serviceability.igird_loss_span110 import issue
    from concrete_pmm_pro.io.project_io import project_from_session_state,apply_project_to_session_state
    s=real_state();g=s['section_geometry']; before=s['girder_strand_layout_table'].copy(deep=True)
    rows=grid.generate(g,first_count=9,rows=5,pitch_x=55,pitch_y=55,side_cover=40,bottom_cover=45,diameter=12.7,minimum_spacing=50,minimum_edge_cl=45)
    assert len(rows[0]['xs'])==9
    assert all(set(r['xs'])<=set(rows[0]['xs']) and r['xs']==[-v for v in r['xs'][::-1]] and r['clear_mm']>=40-1e-6 for r in rows)
    assert all(rows[j]['y_mm']-rows[j-1]['y_mm']==55 for j in range(1,5))
    pd.testing.assert_frame_equal(before,s['girder_strand_layout_table'])
    with pytest.raises(ValueError,match='First row'):grid.generate(g,first_count=30,rows=2,pitch_x=55,pitch_y=55,side_cover=40,bottom_cover=45,diameter=12.7,minimum_spacing=50,minimum_edge_cl=45)
    with pytest.raises(ValueError,match='pitch'):grid.generate(g,first_count=9,rows=5,pitch_x=45,pitch_y=55,side_cover=40,bottom_cover=45,diameter=12.7,minimum_spacing=50,minimum_edge_cl=45)
    grid.mark_review(s); assert issue(s)
    restored={};apply_project_to_session_state(project_from_session_state(s),restored);assert issue(restored)
    print('GRID',rows)

@pytest.mark.parametrize('suffix',['Left Exterior Girder','Interior Girder 3'])
def test_actual_rounded_lifting(monkeypatch,suffix):
    from concrete_pmm_pro.io import girder_sls_import as imp
    s=real_state();monkeypatch.setattr(ap.st,'session_state',s)
    imp.activate_member(s,next(m for m in imp.members(s[imp.BANK_KEY]) if m.endswith(suffix)),save_previous=False)
    r=native.calculate();sig=native.fingerprint(s);before=s['girder_strand_layout_table'].copy(deep=True)
    out=ui.calculate(r,.35,.95)['study'];cs=out['candidates']
    assert len(cs)==5 and all(.35-1e-9<=c['a_m']<=.55+1e-9 for c in cs)
    assert native.current(s) is r and sig==native.fingerprint(s)
    pd.testing.assert_frame_equal(before,s['girder_strand_layout_table'])
    assert all(c['rounded_targets'][opt.STAGES[1]]>=c['targets'][opt.STAGES[1]]-1e-8 for c in cs)
    assert all(c['lifting_dc_at_target']<=.95+1e-7 for c in cs)
    assert not any(c['near_end'] for c in cs)
    assert any(c['status']=='CONDITIONAL REVIEW' for c in cs)
    assert cs[0]['a_m']==pytest.approx(.55)
    assert cs[0]['rounded_targets'][opt.STAGES[1]]==41
    assert all(c['status']!='PASS' for c in cs)
    assert out['service']['points']==696
    assert out['debonding_status']=='FAIL'
    with pytest.raises(ValueError,match='0.20L'):opt.sleeve_variant(s,.25)
    if os.environ.get('CSP115_EVIDENCE'):Path(os.environ['CSP115_EVIDENCE']+'_'+suffix.replace(' ','_')+'.json').write_text(json.dumps(out,indent=2,allow_nan=False))
    print('FIRST',cs[0]['a_m'],cs[0]['rounded_targets'],cs[0]['status'],'STATIONS',out['stations'])
