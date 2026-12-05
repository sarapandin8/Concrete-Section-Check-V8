from copy import deepcopy
import numpy as np
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import slab_detail120 as d, slab_design66 as design, slab_optimize119 as z
from test_slab_optimize119 import model

@pytest.fixture(scope='module')
def sample():
    r,p=model();s=z.search(r,p,min_length=3,max_zones=3)
    assert s['zones'];return r,p,s

def test_aligned_continuous_grid_replay_and_quantity(sample):
    r,p,s=deepcopy(sample);before=r['rows'].copy(deep=True)
    q=d.study(r,s,p)
    assert q['native_covered']==len(before) and not q['full_deck_acceptance']
    assert q['detail_mass']==pytest.approx(q['base_mass']+q['extra_mass'])
    assert q['status']!='PASS'
    pd.testing.assert_frame_equal(r['rows'],before)
    if not q['schedule'].empty:
        assert (q['schedule']['Combined spacing (mm)']==q['schedule']['Additional spacing (mm)']/2).all()
        assert (q['schedule']['Extension target (m)']*1000>=q['schedule']['ld reference (mm)']).all()


def controlled(sample,spacing=100,mat=1):
    r,p,s=deepcopy(sample); orig=r['steel'];s['zones']=[]
    for i in range(3):
        a=orig.spacing.copy()
        if i==1:a[mat]=spacing
        s['zones'].append({'start':4.*i,'end':4.*(i+1),'elements':{str(i)},'steel':design.with_spacing(orig,a)})
    return r,p,s


def test_midpoint_spacing_and_extension(sample):
    r,p,s=controlled(sample);q=d.study(r,s,p);t=q['schedule'].iloc[0]
    assert t['Combined spacing (mm)']==75 and t['Additional spacing (mm)']==150
    assert t['Start (m)']==pytest.approx(4-t['Extension target (m)'])
    assert t['End (m)']==pytest.approx(8+t['Extension target (m)'])
    assert t['Nominal extra kg']==pytest.approx((t['End (m)']-t['Start (m)'])*2*r['steel'].area[1]*.00785)
    assert len(q['checks'].query("Type == 'Extension grid'"))==2
    assert q['native_covered']==6


def test_more_than_half_cutoff_and_transverse_change_blocked(sample):
    r,p,s=controlled(sample,50)
    with pytest.raises(ValueError,match='staggered'):d.study(r,s,p)
    r,p,s=controlled(sample,100,2)
    with pytest.raises(ValueError,match='Transverse'):d.study(r,s,p)


def test_edge_anchor_not_inferred_and_no_double_count(sample):
    r,p,s=controlled(sample); s['zones'][0]['steel']=s['zones'][1]['steel'];s['zones'][2]['steel']=s['zones'][1]['steel']
    q=d.study(r,s,p);t=q['schedule'].iloc[0]
    assert len(q['schedule'])==1 and t['Start (m)']==0 and t['End (m)']==12
    assert t['Edge / anchorage review'] and t['Status']=='REVIEW REQUIRED'
    assert t['Nominal extra kg']==pytest.approx(12*2*r['steel'].area[1]*.00785)


def test_geometry_hole_overlap_and_bad_zone_guard(sample):
    r,p,s=controlled(sample);r['geometry'].elements['1'][:,1]*=.5
    with pytest.raises(ValueError,match='gap'):d.study(r,s,p)
    r,p,s=controlled(sample);r['geometry'].elements['1'][:,0]-=.1
    with pytest.raises(ValueError,match='overlap'):d.study(r,s,p)
    r,p,s=controlled(sample);s['zones'][1]['elements']={'0'}
    with pytest.raises(ValueError,match='partition'):d.study(r,s,p)


def test_failed_solver_not_hidden(sample):
    r,p,s=controlled(sample);r['rows']['Mx']=1e6
    q=d.study(r,s,p);assert q['status']=='PREVIEW FAIL / TARGET NOT MET'
    assert not q['checks']['Within numeric target'].all()


def test_plot_and_runtime_reset(sample):
    from concrete_pmm_pro.visualization.slab_detail120 import figure
    from concrete_pmm_pro.ui.slab_detail120 import KEY
    from concrete_pmm_pro.io.project_io import project_from_session_state,project_to_json,project_from_json,apply_project_to_session_state
    from test_slab_shell56 import model_state
    r,p,s=controlled(sample);q=d.study(r,s,p);fig=figure(q)
    assert fig.layout.meta['schematic'] and not fig.layout.meta['full_deck_acceptance']
    assert len(fig.data)==3
    state=model_state();state[KEY]={'fake':1};txt=project_to_json(project_from_session_state(state));assert KEY not in txt
    apply_project_to_session_state(project_from_json(txt),state);assert KEY not in state


def test_rotated_deck_same_quantities(sample):
    r,p,s=controlled(sample);q=d.study(r,s,p);rot=np.array([[0,-1],[1,0]])
    r['geometry'].elements={e:xy@rot.T+20 for e,xy in r['geometry'].elements.items()};r['geometry'].parent_axes={'A':{'long':[0.,1.,0.]}}
    qq=d.study(r,s,p);assert qq['detail_mass']==pytest.approx(q['detail_mass'])
