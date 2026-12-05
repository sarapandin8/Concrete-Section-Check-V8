import json, os
from pathlib import Path
import pytest
from concrete_pmm_pro.serviceability import igird_stageopt112 as adv
from concrete_pmm_pro.ui import igird_stageopt112 as ui, igird_sls53_results as results, analysis_page as ap
from test_igird_modelsync109 import real_state

@pytest.mark.parametrize('load',[{'Stage':'Lifting stage','Mx':1.},{'Stage':'Transfer stage','N':float('nan')},{'Stage':'Construction stage','Vy':''}])
def test_scope_rejects_unsupported_loads(load):
    from test_igird_stageverify111 import seed
    with pytest.raises(ValueError):adv.validate_scope(seed(),[load])


def test_real_advisor_reuses_native_and_does_not_mutate(monkeypatch):
    s=real_state();monkeypatch.setattr(ap.st,'session_state',s)
    native=results.calculate();sig=results.fingerprint(s)
    before=s['girder_strand_layout_table'].copy(deep=True)
    out=ui.calculate(native)['study']
    assert results.fingerprint(s)==sig and results.current(s) is native
    import pandas as pd
    pd.testing.assert_frame_equal(before,s['girder_strand_layout_table'])
    base=out['candidates'][0];assert out['stations']>=100
    for stage in adv.STAGES:
        assert base['checks'][stage]['dc']>=native['stages'][stage]['summary']['Utilization']-1e-7
    for c in out['candidates']:
        if c['kind']=='lifting':
            assert c['checks'][adv.STAGES[0]]==base['checks'][adv.STAGES[0]]
            assert c['checks'][adv.STAGES[2]]==base['checks'][adv.STAGES[2]]
        if c['kind']=='strength':
            for stage in adv.STAGES[:2]:
                assert c['checks'][stage]['tension_mpa']==base['checks'][stage]['tension_mpa']
                assert c['checks'][stage]['tension_limit']==pytest.approx(1.38)
        assert all(v['status'] in ('REVIEW','Preview FAIL') for v in c['checks'].values())
    assert {c['kind'] for c in out['candidates']}=={'baseline','lifting','strength','debond'}
    if os.environ.get('CSP112_EVIDENCE'):
        Path(os.environ['CSP112_EVIDENCE']).write_text(json.dumps(out,indent=2,allow_nan=False))
    s['section_parameters']={**s['section_parameters'],'D1_mm':1501.}
    with pytest.raises(ValueError,match='Recalculate'):ui.calculate(native)
