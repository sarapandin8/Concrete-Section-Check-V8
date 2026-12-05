from copy import deepcopy
import numpy as np
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import slab_advisor118 as a, slab_design66 as d
from concrete_pmm_pro.analysis.slab_connections59 import INCLUDED
from test_slab_design66 import example
from test_slab_shell56 import model_state


def test_layer_depth_recomputed_with_outer_cover_fixed():
    r,p=example();s=a.candidate_steel(r['steel'],[20,25,20,25],[125]*4)
    np.testing.assert_allclose(s.centre,[70,77.5,50,52.5])
    np.testing.assert_allclose(s.centre[2:]-s.diameter[2:]/2,[40,40])
    np.testing.assert_allclose(s.area,np.pi*s.diameter**2/4*8)


def test_search_rechecks_all_native_and_preserves_model():
    r,p=example(m=100,spacing=250);r['reinforcement_proposal']=d.propose(r,p)
    before=r['rows'].copy(deep=True);s=a.search(r,p,diameters=(16,20,25),max_trials=12)
    assert len(s['trials'])>3
    assert any(x['known_numeric_within_limits'] for x in s['trials'])
    assert any(x['status']=='Preview FAIL' for x in s['trials'])
    assert all(not x['full_deck_acceptance'] and not x['applied_to_project'] for x in s['trials'])
    for x in s['trials']:
        if 'summary' in x:
            assert x['native_rechecked']==len(before)
            assert x['field_governor']['Joint'] in before.Joint.tolist()
            assert x['field_dc']>0
            assert x['status']!='PASS'
    pd.testing.assert_frame_equal(r['rows'],before)
    np.testing.assert_array_equal(r['steel'].spacing,[250]*4)
    assert len(a.table(s))==len(s['trials'])


def test_reject_overlapping_mats_and_congested_spacing():
    r,p=example();r['rows']['Thickness (mm)']=160.
    with pytest.raises(ValueError,match='overlap'):a.evaluate(r,a.candidate_steel(r['steel'],[32]*4,[150]*4),p)
    r,p=example()
    with pytest.raises(ValueError,match='spacing'):a.evaluate(r,a.candidate_steel(r['steel'],[32]*4,[50]*4),p)


def test_unknown_and_excluded_are_not_certified():
    r,p=example(m=1);r['incomplete']=True;r['rows'].loc[0,INCLUDED]=False
    out=a.evaluate(r,r['steel'],{})
    assert out['unresolved_source_or_component'] and out['native_rechecked']==1
    assert out['status']=='REVIEW REQUIRED'
    r['rows'][INCLUDED]=False
    with pytest.raises(ValueError,match='No retained'):a.evaluate(r,r['steel'],p)


def test_full_import_fixture_candidate_source_parity():
    state=model_state();r=d.calculate(state);before=r['rows'].copy(deep=True)
    s=a.search(r,state['section_parameters'],diameters=(16,20),max_trials=5)
    assert len(s['trials'])>=3
    for x in s['trials']:
        if 'summary' in x:
            assert x['native_rechecked']==r['design_rows']
            g=x['field_governor'];mask=np.ones(len(before),bool)
            for k,v in g.items():mask &= before[k].eq(v).to_numpy() if pd.notna(v) else before[k].isna().to_numpy()
            assert mask.any()
    pd.testing.assert_frame_equal(before,r['rows'])


def test_targeted_trial_keeps_unaffected_mats():
    r,p=example(m=100,spacing=250)
    baseline=a.evaluate(r,r['steel'],p)
    candidates=list(a.candidates(r,p,baseline=baseline))
    targeted=[s for name,s in candidates if name.startswith('Targeted')]
    assert targeted
    for s in targeted:
        assert np.array_equal(s.diameter[2:],r['steel'].diameter[2:])
        assert np.array_equal(s.spacing[2:],r['steel'].spacing[2:])


def test_runtime_advisor_state_is_not_saved_and_resets_on_project_load():
    from concrete_pmm_pro.io.project_io import project_from_session_state,project_to_json,project_from_json,apply_project_to_session_state
    from concrete_pmm_pro.ui.slab_advisor118 import KEY
    state=model_state();state[KEY]={'signature':'old','study':{'fake_candidate':1}}
    text=project_to_json(project_from_session_state(state))
    assert KEY not in text and 'fake_candidate' not in text
    apply_project_to_session_state(project_from_json(text),state)
    assert KEY not in state


def test_unavailable_support_faces_remain_review():
    from test_slab_connections59 import connected_state
    state=connected_state();r=d.calculate(state);faces=r['support_faces'].copy(deep=True)
    assert len(faces) and faces['Target in accepted scope'].any()
    e=a.evaluate(r,r['steel'],state['section_parameters'])
    assert e['face_rechecked']==int((faces['Target in accepted scope'] & faces[INCLUDED]).sum())
    assert e['unresolved_source_or_component'] and e['status']!='PASS'
    assert e['summary'].set_index('Check').loc['Shear · transverse','Status']=='REVIEW'
    pd.testing.assert_frame_equal(faces,r['support_faces'])
