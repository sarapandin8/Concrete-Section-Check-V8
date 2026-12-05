from types import SimpleNamespace
from copy import deepcopy
import numpy as np
import pandas as pd
import pytest
from concrete_pmm_pro.analysis import slab_optimize119 as z, slab_advisor118 as a, slab_aashto63 as c
from concrete_pmm_pro.analysis.slab_connections59 import INCLUDED
from test_slab_design66 import example


def model():
    r,p=example(spacing=150);rows=[];els={}
    for i,m in enumerate([5,100,5]):
        x=i*4.;e=str(i);els[e]=np.array([[x,0],[x+4,0],[x+4,2],[x,2]])
        a=r['rows'].copy();a['AreaElem']=e;a['X (m)']=[x,x+4];a['Y (m)']=[0,2];a['Mx']=[m,-m/2];rows.append(a)
    r['rows']=pd.concat(rows,ignore_index=True);r['geometry']=SimpleNamespace(elements=els,parent_axes={'A':{'long':[1.,0.,0.]}})
    return r,p


def test_zones_whole_source_and_savings():
    r,p=model();before=r['rows'].copy(deep=True);s=z.search(r,p,min_length=3,max_zones=3)
    assert s['zones'] and s['zoned_mass']<=s['uniform_mass']+1e-8
    assert len(s['zones'])<=3
    ids=[i for a in s['zones'] for i in a['source_indices']];assert sorted(ids)==list(before.index)
    for a in s['zones']:
        assert a['end']-a['start']>=3-1e-8
        assert a['evaluation']['max_dc']<=1+1e-10
        assert a['evaluation']['status']=='REVIEW REQUIRED'
        np.testing.assert_array_equal(a['steel'].diameter,r['steel'].diameter)
        assert (a['steel'].spacing<=r['steel'].spacing).all()
    assert not s['applied_to_project'] and not s['full_deck_acceptance']
    pd.testing.assert_frame_equal(before,r['rows'])


def test_missing_mesh_and_degenerate_guard():
    r,p=model();r['geometry'].elements.pop('0')
    with pytest.raises(ValueError,match='coverage'):z.bands(r)
    r,p=model();r['geometry'].elements['0'][:]=0
    with pytest.raises(ValueError,match='Degenerate'):z.bands(r)


def test_crossing_element_not_split():
    r,p=model();r['geometry'].elements['1'][:,0]=[3,8,8,3]
    b=z.bands(r);assert len(b)<3
    assert sorted(e for a in b for e in a['elements'])==['0','1','2']


def test_rotated_axes_and_projected_area():
    r,p=model();q=np.array([[0,-1],[1,0.]])
    r['geometry'].elements={e:xy@q.T+10 for e,xy in r['geometry'].elements.items()}
    r['geometry'].parent_axes={'A':{'long':[0,1,0]}}
    b=z.bands(r);assert sum(a['area'] for a in b)==pytest.approx(24)
    assert b[0]['start']==0 and b[-1]['end']==12


def test_support_face_boundary_rechecked_both_and_missing_position_blocked():
    r,p=model();r['support_faces']=pd.DataFrame({'X (m)':[4.],'Y (m)':[1.]})
    b=z.bands(r);assert sum(len(a['faces']) for a in b)==2
    r['support_faces'].loc[0,'X (m)']=99.
    with pytest.raises(ValueError,match='outside'):z.bands(r)


def test_excluded_band_never_omitted():
    r,p=model();r['rows'].loc[r['rows'].AreaElem.eq('1'),INCLUDED]=False
    with pytest.raises(ValueError,match='no retained'):z.bands(r)


def test_no_numeric_solution_and_no_project_mutation():
    r,p=model();r['rows']['Mx']=1e6
    s=z.search(r,p,max_zones=1)
    assert not s['zones'] and s['status']=='NO FEASIBLE ZONING FOUND'
    assert s['zoned_mass'] is None


def test_plot_categorical_and_project_reload():
    from concrete_pmm_pro.visualization.slab_optimize119 import figure
    from concrete_pmm_pro.io.project_io import project_from_session_state,project_to_json,project_from_json,apply_project_to_session_state
    from concrete_pmm_pro.ui.slab_optimize119 import KEY
    from test_slab_shell56 import model_state
    r,p=model();s=z.search(r,p,max_zones=1)
    f=figure(r,s);assert f.layout.meta['display_is_utilization']==False
    assert len(f.data)==len(s['zones'])
    state=model_state();state[KEY]={'fake':1};txt=project_to_json(project_from_session_state(state));assert KEY not in txt
    apply_project_to_session_state(project_from_json(txt),state);assert KEY not in state
