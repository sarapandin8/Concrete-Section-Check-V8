"""Read-only native N–M field maps; display isolines on the same native fan.
No source force scaling, no interpolation used as engineering evidence.
"""
import math
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from .slab_smooth116 import _fan_data, MODES
from .slab_shell56 import plan_figure, element_envelope, ALL_CASES, view_column
from .slab_print72 import GIRDER
from concrete_pmm_pro.analysis.slab_shell56 import GROUPS
from concrete_pmm_pro.analysis.slab_connections59 import INCLUDED
from concrete_pmm_pro.analysis.slab_integrated122 import VERSION

VIEWS=['N–M field',*GROUPS]


def add_isolines(fig,result,selected,levels,*,ratio=True):
    """Triangle-plane intersections; never join across ineligible cells.
    Entire flat triangles are omitted (no unique isoline).
    """
    cells,vv=_fan_data(result['geometry'].elements,selected,ratio=ratio)
    for level in levels:
        segments=[]
        for elem,(p,v,_) in cells.items():
            centre=p.mean(0); vals=[vv[(tuple(np.round(q,8)),elem)] for q in p]
            for i in range(len(p)):
                j=(i+1)%len(p);xy=[centre,p[i],p[j]];z=[v,vals[i],vals[j]]
                if not min(z)<=level<=max(z) or min(z)==max(z):continue
                hits=[]
                for a,b in ((0,1),(1,2),(2,0)):
                    if z[a]==level:hits.append(xy[a])
                    if (z[a]<level<z[b]) or (z[b]<level<z[a]):
                        hits.append(xy[a]+(xy[b]-xy[a])*(level-z[a])/(z[b]-z[a]))
                if len(hits)==2 and np.linalg.norm(hits[0]-hits[1])>1e-10:
                    segments.extend([hits[0],hits[1],[np.nan,np.nan]])
        if segments:
            q=np.asarray(segments);fig.add_trace(go.Scatter(x=q[:,0],y=q[:,1],mode='lines',line={'color':GIRDER,'width':.8},name=f'Isoline {level:g}',showlegend=False,hovertemplate=f'Display isoline {level:g}<extra></extra>',connectgaps=False))
    fig.update_layout(meta={**(fig.layout.meta or {}),'isoline_levels':list(levels),'isoline_source':'display-only native fan; gaps retained'})
    return fig


def _trial_result(result,trial):
    u=trial.get('uls') or {};data=u.get('stored_field' if trial['trial']==0 else 'comparison_field')
    if data is None:raise ValueError('Stored trial field unavailable; run current integrated study')
    source=result['rows'];native=source.loc[source[INCLUDED]]
    if not source.index.is_unique or not data.index.is_unique or not data.index.equals(native.index):raise ValueError('Trial source index mismatch')
    cols=['N–M field D/C',*[g+s for g in GROUPS for s in (' D/C',' As required (mm²/m)')]]
    if not set(cols)<=set(data.columns):raise ValueError('Incomplete field evidence')
    # No stale other-check columns are presented as candidate values.
    keys=['Area','AreaElem','Joint','OutputCase','StepType','StepNum','X (m)','Y (m)',INCLUDED,'Source incomplete']
    rows=source[[k for k in keys if k in source]].copy();rows=rows.join(data[cols]);rows['Controlling check']='Nominal N–M field only';rows['Combined N–M–V status']='REVIEW'
    return {**result,'rows':rows,'steel':trial['steel']}


def comparison(result,study,trial_id,view='N–M field',mode=MODES[1],isoline=True):
    if view not in VIEWS:raise ValueError('Unsupported comparison check')
    if study.get('version')!=VERSION or not result.get('fingerprint') or study.get('source_fingerprint')!=result['fingerprint'] or not study.get('complete_coverage'):
        raise ValueError('Current compatible complete study required')
    trials={t['trial']:t for t in study['trials']};ids=(0,trial_id)
    if trial_id==0 or trial_id not in trials:raise ValueError('Select a calculated alternative')
    records=[_trial_result(result,trials[i]) for i in ids];env=[element_envelope(r,view=view) for r in records]
    maxima=[float(x['Map D/C'].max()) for x in env];maximum=max([1.05,*[v for v in maxima if math.isfinite(v)]])
    if not all(math.isfinite(v) for v in maxima):raise ValueError("No comparable native map values")
    figures=[]
    for r,e,i,peak in zip(records,env,ids,maxima):
        fig=plan_figure(r,view=view,display_mode=mode,shared_maximum=maximum)
        if isoline and mode!=MODES[0]:add_isolines(fig,r,e,[v for v in (.25,.5,.75,1.,1.25,1.5,2.,3.,5.) if v<maximum])
        # Distinct titles retain source status; never call a field-only plot a PASS.
        title=f'{"Original" if i==0 else f"Trial {i}"} · {view}'
        fig.update_layout(title={'text':title,'x':.5},height=375,meta={**(fig.layout.meta or {}),'trial':i,'field_only':True,'native_peak':peak if math.isfinite(peak) else None})
        figures.append(fig)
    rows=[]
    for j,g in enumerate(GROUPS):
        a,b=(trials[i]['steel'] for i in ids);rows.append({'Mat':g,'Original':f'DB{a.diameter[j]:g}@{a.spacing[j]:g}','Alternative':f'DB{b.diameter[j]:g}@{b.spacing[j]:g}','Original As (mm²/m)':a.area[j],'Alternative As (mm²/m)':b.area[j]})
    return figures,pd.DataFrame(rows)
