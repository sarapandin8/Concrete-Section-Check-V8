"""Native element polygons, categorical proposed zones (not a D/C contour)."""
import numpy as np
import plotly.graph_objects as go
from .slab_print72 import SAFE_FILL,MID_FILL,LIMIT_FILL,GIRDER,add_plan_references,apply_print_layout
from .plot_readability import apply_global_plot_readability


def figure(result,study):
    fig=go.Figure();palette=(SAFE_FILL,MID_FILL,LIMIT_FILL,'#9a8baf')
    for i,z in enumerate(study['zones']):
        x=[];y=[]
        for eid in sorted(z['elements']):
            p=np.asarray(result['geometry'].elements[eid]);p=np.vstack([p,p[0]])
            x.extend([*p[:,0],None]);y.extend([*p[:,1],None])
        name=f"Z{i+1:02d} · {z['start']:.2f}–{z['end']:.2f} m"
        detail='<br>'.join(f'{g}: DB{d:g}@{s:g}' for g,d,s in zip(('Top long.','Bottom long.','Top trans.','Bottom trans.'),z['steel'].diameter,z['steel'].spacing))
        fig.add_trace(go.Scatter(x=x,y=y,mode='lines',fill='toself',fillcolor=palette[i],line=dict(color=GIRDER,width=.5),name=name,hoveron='fills',hoverinfo='name+text',text=detail))
    fig.update_layout(title='Proposed reinforcement zones — REVIEW',height=470,legend=dict(orientation='h'),meta={'zoning':True,'display_is_utilization':False,'full_deck_acceptance':False})
    fig.update_xaxes(title='Global X (m)');fig.update_yaxes(title='Global Y (m)',scaleanchor='x',scaleratio=1)
    if study['zones']:add_plan_references(fig,result)
    return apply_global_plot_readability(apply_print_layout(fig))
