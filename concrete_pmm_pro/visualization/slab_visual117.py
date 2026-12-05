"""Read-only inspection of exact stored slab records; no interpolated design values."""
from __future__ import annotations

import hashlib
import json
import math
from html import escape
from collections.abc import Mapping

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from concrete_pmm_pro.analysis.slab_shell56 import GROUPS
from concrete_pmm_pro.analysis.slab_connections59 import INCLUDED
from .slab_shell56 import ALL_CASES, view_column
from .slab_print72 import RESPONSE, FAIL, GIRDER, UNKNOWN
from .plot_readability import apply_global_plot_readability

IDENTITY = ('Area','AreaElem','Joint','OutputCase','StepType','StepNum')
TAG = 'SLAB.VISUAL117'


def context_token(result, view, case):
    """Selection payload is valid only for this current analysis and filter."""
    return hashlib.sha256(json.dumps([result['fingerprint'],view,case],default=str).encode()).hexdigest()[:20]


def selection_element(event, token, elements):
    if not isinstance(event, Mapping): return None
    sel = event.get('selection', {})
    if not isinstance(sel, Mapping): return None
    pts = sel.get('points', [])
    if not isinstance(pts,(tuple,list)) or len(pts)!=1: return None
    p=pts[0]
    data=p.get('customdata') if isinstance(p,Mapping) else None
    if not isinstance(data,(list,tuple)) or len(data)!=3 or data[0]!=TAG or data[1]!=token: return None
    return data[2] if isinstance(data[2],str) and data[2] in elements else None


def add_pick_points(fig, result, token):
    """Explicit centre handles; do not pick raster pixels or infer a corner."""
    ids=list(result['geometry'].elements)
    centres=np.array([np.asarray(result['geometry'].elements[e])[:,:2].mean(0) for e in ids])
    if not len(ids):return fig
    fig.add_trace(go.Scatter(x=centres[:,0],y=centres[:,1],mode='markers',
        marker={'size':7,'color':'rgba(35,58,77,.55)','line':{'color':'white','width':.7}},
        customdata=[[TAG,token,str(e)] for e in ids],text=[escape(str(e)) for e in ids],
        name='Inspect element',hovertemplate='Element %{text}<br>Click to inspect native records<extra></extra>',
        selected={'marker':{'size':10,'color':RESPONSE}},unselected={'marker':{'opacity':.75}}))
    fig.update_layout(clickmode='event+select',dragmode='zoom')
    return fig


def source_records(result, element, case=ALL_CASES):
    source=result['rows']; mask=source['AreaElem'].eq(element)
    if case!=ALL_CASES:mask &= source['OutputCase'].eq(case)
    rows=source.loc[mask].copy()
    if not rows.index.is_unique:raise ValueError('Stored row identities are not unique.')
    return rows


def default_record(rows, envelope_row):
    """Match all native identity fields, including numeric step and null steps."""
    if rows.empty:return None
    if envelope_row is not None:
        mask=pd.Series(True,index=rows.index)
        for c in IDENTITY:
            if c not in rows or c not in envelope_row:continue
            v=envelope_row[c]
            mask &= rows[c].isna() if pd.isna(v) else rows[c].eq(v)
        matched=rows.loc[mask]
        if len(matched)==1:return matched.index[0]
    # No silent substitution of another case or excluded record for a governor.
    return None


def record_label(row):
    step=row.get('StepNum')
    n='' if pd.isna(step) else f' / {step}'
    return f"{row['OutputCase']} · {row['StepType']}{n} · joint {row['Joint']} · {'EXCLUDED' if not row.get(INCLUDED,True) else row.get('Status','REVIEW')}"


def mat_table(result,row):
    steel=result['steel']; entries=[]
    for i,g in enumerate(GROUPS):
        included=bool(row.get(INCLUDED,True))
        req=row.get(g+' As required (mm²/m)',np.nan) if included else np.nan
        dc=row.get(g+' D/C',np.nan) if included else np.nan
        entries.append({'Mat':g,'Bar diameter (mm)':steel.diameter[i],'Spacing (mm)':steel.spacing[i],
            'Clear cover (mm)':steel.centre[i]-steel.diameter[i]/2,
            'As provided (mm²/m)':steel.area[i],'As required (mm²/m)':req,'D/C':dc})
    return pd.DataFrame(entries)


def action_table(row):
    """Retain simultaneous signed actions; never combine independent maxima."""
    return pd.DataFrame([{'Axes':label,**{c:row.get(k,np.nan) for c,k in zip(
        ['N1 (kN/m)','N2 (kN/m)','N12 (kN/m)','M1 (kN·m/m)','M2 (kN·m/m)','M12 (kN·m/m)','V1 (kN/m)','V2 (kN/m)'],keys)}}
        for label,keys in [('CSI local',('F11','F22','F12','M11','M22','M12','V13','V23')),
                           ('Slab L/T',('Nx','Ny','Nxy','Mx','My','Mxy','Vx','Vy'))]])


def section_figure(result,row):
    """Local 1 m representative strips, not a surveyed global rebar detail."""
    h=float(row['Thickness (mm)']);steel=result['steel']
    if not math.isfinite(h) or h<=0:raise ValueError('Local slab thickness is unavailable.')
    if np.any(steel.centre-steel.diameter/2<0) or np.any(steel.centre+steel.diameter/2>h):
        raise ValueError('Stored mat geometry lies outside the local thickness.')
    fig=make_subplots(rows=1,cols=2,subplot_titles=('Transverse cut · along T','Longitudinal cut · along L'),horizontal_spacing=.10)
    # Each section has bars parallel to the cut in elevation and orthogonal
    # bars as scaled circles. Phase is illustrative; actual centres in depth
    # and bar spacing/diameter come directly from the current four-mat inputs.
    for col,(parallel,across) in enumerate([((2,3),(0,1)),((0,1),(2,3))],1):
        fig.add_shape(type='rect',x0=0,x1=1000,y0=0,y1=h,fillcolor='#e5ebf0',line={'color':GIRDER,'width':1.2},row=1,col=col)
        for i in parallel:
            z=h-steel.centre[i] if i%2==0 else steel.centre[i];d=steel.diameter[i]
            color=RESPONSE if i%2==0 else '#388873'
            fig.add_shape(type='rect',x0=12,x1=988,y0=z-d/2,y1=z+d/2,fillcolor=color,line={'width':0},row=1,col=col)
        for i in across:
            z=h-steel.centre[i] if i%2==0 else steel.centre[i];d=steel.diameter[i];s=steel.spacing[i]
            # A symmetric sample in a representative strip, not physical edge cover.
            n=min(200,int((500-d/2)//s));xs=500+np.arange(-n,n+1)*s
            for x in xs:
                fig.add_shape(type='circle',x0=x-d/2,x1=x+d/2,y0=z-d/2,y1=z+d/2,fillcolor=RESPONSE if i%2==0 else '#388873',line={'color':'white','width':.6},row=1,col=col)
        fig.add_trace(go.Scatter(x=[-30,-30],y=[0,h],mode='lines+markers',marker={'size':4,'color':GIRDER},line={'color':GIRDER,'width':1},showlegend=False,hoverinfo='skip'),row=1,col=col)
        fig.add_annotation(x=-40,y=h/2,text=f'{h:.1f} mm',textangle=-90,showarrow=False,xanchor='right',row=1,col=col)
        fig.update_xaxes(range=[-105,1040],title='Representative strip (mm)',showgrid=False,zeroline=False,row=1,col=col)
        fig.update_yaxes(range=[-25,h+40],title='Depth from bottom (mm)' if col==1 else None,showgrid=False,zeroline=False,scaleanchor='x' if col==1 else 'x2',scaleratio=1,row=1,col=col)
    fig.update_layout(template='plotly_white',height=max(320,min(630,int(h*.55+150))),margin={'l':65,'r':35,'t':60,'b':65},showlegend=False,meta={'source':'stored local thickness and current four-mat geometry','record':record_label(row),'strip_width_mm':1000,'bar_phase':'illustrative'})
    return apply_global_plot_readability(fig)
