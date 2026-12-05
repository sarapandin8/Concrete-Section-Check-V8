from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest
from concrete_pmm_pro.visualization.slab_smooth116 import raster, steel_figures,MODES
from concrete_pmm_pro.visualization.slab_shell56 import plan_figure,ALL_CASES,element_envelope
from concrete_pmm_pro.analysis import slab_shell56 as engine
from test_slab_shell56 import model_state


def cell(x,y=0):return np.array([[x,y],[x+1,y],[x+1,y+1],[x,y+1]])

def test_raster_masks_and_threshold():
    elements={'a':cell(0),'b':cell(1),'c':cell(2),'d':cell(4),'e':cell(5)}
    s=pd.DataFrame({'Map D/C':[.2,.8,1.5,.7,.6],'Map unresolved':[False,False,False,True,False],'Excluded records':[0,0,0,0,1]},index=list(elements))
    x,y,z,n=raster(elements,s,resolution=120)
    assert n==3 and np.isnan(z[:,x>=3]).all()
    assert np.nanmax(z[:,x<2])<=1 and np.nanmin(z[:,(x>=2)&(x<3)])>1
    assert np.any((z[:,x<1]>.2)&(z[:,x<1]<.8))
    assert np.nanmin(z)==pytest.approx(.2) and np.nanmax(z)==pytest.approx(1.5)


def test_actual_fixture_four_maps_and_raw_governing_invariance():
    r=engine.calculate(model_state());before=r['rows'].copy(deep=True)
    # Set finite explicit test D/C for a known peak. Existing source fixture is synthetic, not user slab.
    r['rows']['Field D/C']=.6;r['rows']['Status']='Preview PASS'
    r['rows'].loc[r['rows'].index[0],'Field D/C']=2.3
    raw=plan_figure(r);sm=plan_figure(r,display_mode=MODES[2])
    assert next(t for t in raw.data if t.name.startswith('Gov.')).name==next(t for t in sm.data if t.name.startswith('Gov.')).name
    assert sm.layout.meta['display_interpolation'] and any(t.name=='Native mesh' for t in sm.data)
    modified=r['rows'].copy(deep=True)
    f=steel_figures(r,ALL_CASES,MODES[1]);assert set(f)==set(engine.GROUPS)
    assert len({g.layout.meta['shared_maximum'] for g in f.values()})==1
    pd.testing.assert_frame_equal(modified,r['rows'])
    for group,fig in f.items():
        assert fig.layout.meta['quantity']=='required As mm²/m'
        assert any((t.name or '').startswith('Max As ') for t in fig.data)


def test_no_values_remains_missing():
    r=engine.calculate(model_state());r['rows'].loc[:,[g+' As required (mm²/m)' for g in engine.GROUPS]]=np.nan
    f=steel_figures(r,ALL_CASES,MODES[1]);assert all(not any((t.name or '').startswith('Max As ') for t in fig.data) for fig in f.values())
