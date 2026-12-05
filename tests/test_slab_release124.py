"""Cross-workflow gates: real import identities, current evidence, no result persistence."""
import numpy as np
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import slab_integrated122 as e
from test_slab_integrated122 import service_for
from test_slab_design66 import example

@pytest.mark.parametrize('change',['joint','area','x','thickness','inconsistent'])
def test_cross_bank_mismatch_with_equal_counts(change):
    r,p=example(m=1,spacing=150)
    r['rows']['Area']='A'
    s,c=service_for(r,2.)
    assert e.matching_native_geometry(r,s)
    if change=='joint':s.loc[0,'Joint']='wrong'
    elif change=='area':s.loc[0,'Area']='other'
    elif change=='x':s.loc[0,'X (m)']+=.1
    elif change=='thickness':s.loc[0,'Thickness (mm)']+=10
    else:
        s2=s.copy();s2['OutputCase']='S2';s2.loc[0,'X (m)']+=.1
        s=pd.concat([s,s2],ignore_index=True);c=pd.concat([c,c.assign(OutputCase='S2')],ignore_index=True)
    assert e.coverage_complete(s,c)
    assert not e.matching_native_geometry(r,s)
    q=e.search(r,s,c,p,max_trials=1)
    assert not q['complete_coverage'] and not any(t['eligible'] for t in q['trials'])


def test_cross_bank_independent_cases_and_order():
    r,p=example(m=1,spacing=150);r['rows']['Area']='A'
    s,c=service_for(r,2.);s=s.iloc[::-1].reset_index(drop=True)
    assert e.matching_native_geometry(r,s)
    assert e.search(r,s,c,p,max_trials=1)['complete_coverage']


def test_native_import_save_load_and_service_replay():
    from concrete_pmm_pro.io import slab_shell_import as imp
    from concrete_pmm_pro.io.project_io import project_from_session_state,project_to_json,project_from_json,apply_project_to_session_state
    from concrete_pmm_pro.analysis import slab_crack121 as crack
    from concrete_pmm_pro.analysis.slab_shell56_geometry import recover,steel_axis_forces
    from concrete_pmm_pro.reporting import slab_report123 as report
    from test_slab_crack121 import make_service
    from test_slab_shell56 import model_state
    st=model_state();pkg=imp.current_package(st);f=make_service();s,c=crack.service_rows(pkg,f.getvalue(),f.name)
    g=recover(pkg);raw=pkg.tables['forces'].loc[pkg.tables['forces'].Area.isin(set(g.corners.Area))].merge(g.corners,on=crack.IDS,how='left',validate='many_to_one')
    u=steel_axis_forces(raw,g.parent_axes)
    assert e.matching_native_geometry({'rows':u},s)
    st[report.KEY]={'old':True};st[report.ARTIFACT]={'bytes':b'old'}
    txt=project_to_json(project_from_session_state(st));assert report.KEY not in txt and report.ARTIFACT not in txt
    apply_project_to_session_state(project_from_json(txt),st)
    assert report.KEY not in st and report.ARTIFACT not in st
    s2,c2=crack.service_rows(imp.current_package(st),f.getvalue(),f.name)
    pd.testing.assert_frame_equal(s,s2,check_exact=True);pd.testing.assert_frame_equal(c,c2,check_exact=True)


def test_import_analysis_advisor_word_roundtrip_and_stale_model():
    import hashlib
    from io import BytesIO
    from PIL import Image
    from docx import Document
    from concrete_pmm_pro.analysis import slab_review68 as review, slab_crack121 as crack
    from concrete_pmm_pro.io import slab_shell_import as imp
    from concrete_pmm_pro.io.project_io import project_from_session_state,project_to_json,project_from_json,apply_project_to_session_state
    from concrete_pmm_pro.reporting import slab_report123 as report
    from test_slab_crack121 import make_service
    from test_slab_shell56 import model_state
    state=model_state();source=imp.current_package(state).tables['forces'].copy(deep=True)
    result=review.calculate(state);state[review.RESULT_KEY]=result
    file=make_service();service,coverage=crack.service_rows(imp.current_package(state),file.getvalue(),file.name)
    study=e.search(result,service,coverage,state['section_parameters'],max_trials=2)
    assert len(result['rows'])==64 and len(service)==16 and study['complete_coverage']
    baseline=study['trials'][0]
    assert baseline['uls_dc']<1 and baseline['sls_dc']>1 and baseline['status']=='Preview FAIL' and not baseline['eligible']
    sig=(e.VERSION,result['fingerprint'],hashlib.sha256(file.getvalue()).hexdigest(),2,True,1.,None,())
    saved={'signature':sig,'study':study,'zone':None,'service_filename':file.name};state[report.KEY]=saved
    assert report.current(state)==(result,saved)
    buf=BytesIO();Image.new('RGB',(120,40),'white').save(buf,format='PNG')
    data=report.build(result,saved,renderer=lambda fig:buf.getvalue());doc=Document(BytesIO(data))
    assert len(doc.inline_shapes)==5 and 'REVIEW REQUIRED' in ' '.join(p.text for p in doc.paragraphs)
    state[report.ARTIFACT]={'signature':report.artifact_signature(result,saved,'QA'),'bytes':data}
    pd.testing.assert_frame_equal(source,imp.current_package(state).tables['forces'],check_exact=True)
    state['section_parameters']['deck_fc_MPa']=40.
    assert report.current(state) is None
    state['section_parameters']['deck_fc_MPa']=35.
    text=project_to_json(project_from_session_state(state));apply_project_to_session_state(project_from_json(text),state)
    assert report.current(state) is None and report.ARTIFACT not in state
    restored=review.calculate(state)
    pd.testing.assert_frame_equal(result['rows'],restored['rows'],check_exact=True)
