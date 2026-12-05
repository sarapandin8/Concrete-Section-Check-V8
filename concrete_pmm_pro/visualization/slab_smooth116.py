"""Display-only finite-element interpolation. No solver inputs/results are changed.
Each cell is split into centre-edge triangles; no interpolation across missing,
excluded, incomplete, or opposite pass/fail cells. Raw governing values remain.
"""
from collections import defaultdict
from html import escape
import math
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.colors import sample_colorscale
from . import slab_print72 as printing
from .plot_readability import apply_global_plot_readability
from concrete_pmm_pro.analysis.slab_connections59 import INCLUDED

MODES=['Raw elements','Smooth contour','Smooth + mesh']
NOTE='Display interpolation only; exact source maxima, failures, exclusions, case records and all design checks remain unchanged.'


def _fan_data(elements, selected, *, value='Map D/C', ratio=True):
    """Native edge-connected interpolation, shared by raster and isolines."""
    cells={};edges=defaultdict(list)
    def key(a,b):return tuple(sorted((tuple(np.round(a,8)),tuple(np.round(b,8)))))
    for elem,points in elements.items():
        if elem not in selected.index:continue
        row=selected.loc[elem];v=float(row[value]);p=np.asarray(points,dtype=float)[:,:2]
        if not math.isfinite(v) or v<0 or row.get('Map unresolved',False) or row.get('Map incomplete',False) or row.get('Map excluded',False) or row.get('Excluded records',0):continue
        if len(p) not in (3,4) or not np.isfinite(p).all():continue
        e=np.roll(p,-1,axis=0)-p
        cross=e[:,0]*np.roll(e,-1,axis=0)[:,1]-e[:,1]*np.roll(e,-1,axis=0)[:,0]
        if not (np.all(cross>1e-12) or np.all(cross< -1e-12)):continue
        cls=v>1+1e-8 if ratio else False
        cells[elem]=(p,v,cls)
        for a,b in zip(p,np.roll(p,-1,axis=0)):edges[key(a,b)].append((elem,v,cls))
    # Build vertex-sharing components through actual common edges only. Cells
    # on opposite sides of a failed/unknown/excluded boundary never blend.
    neighbours=defaultdict(set)
    for edge,adj in edges.items():
        if len(adj)==2 and adj[0][2]==adj[1][2]:
            a,b=adj[0][0],adj[1][0]
            for vertex in edge:
                neighbours[(vertex,a)].add(b);neighbours[(vertex,b)].add(a)
    vertex_value={}
    for elem,(p,v,cls) in cells.items():
        for point in p:
            vertex=tuple(np.round(point,8));k=(vertex,elem)
            if k in vertex_value:continue
            seen={elem};stack=[elem]
            while stack:
                for q in neighbours[(vertex,stack.pop())]-seen:
                    seen.add(q);stack.append(q)
            average=sum(cells[q][1] for q in seen)/len(seen)
            for q in seen:vertex_value[(vertex,q)]=average
    return cells,vertex_value


def raster(elements, selected, *, value='Map D/C', ratio=True, resolution=600, return_ids=False):
    """Display-only piecewise linear raster inside eligible native cells."""
    cells,vertex_value=_fan_data(elements,selected,value=value,ratio=ratio)
    allxy=np.concatenate([np.asarray(p)[:,:2] for p in elements.values()]);lo,hi=allxy.min(0),allxy.max(0);extent=hi-lo
    if not np.isfinite(extent).all() or np.min(extent)<=0:raise ValueError('Invalid slab plan extent.')
    n=np.maximum(2,np.ceil(resolution*extent/max(extent)).astype(int))
    x=lo[0]+(np.arange(n[0])+.5)*extent[0]/n[0];y=lo[1]+(np.arange(n[1])+.5)*extent[1]/n[1]
    z=np.full((len(y),len(x)),np.nan)
    for elem,(p,v,cls) in cells.items():
        centre=p.mean(0)
        vertex_vals=[vertex_value[(tuple(np.round(point,8)),elem)] for point in p]
        for i,(a,b) in enumerate(zip(p,np.roll(p,-1,axis=0))):
            # Piecewise linear interpolation from cell centre to its vertices.
            # Shared vertices agree within each compatible connected component.
            for u,w,vu,vw in ((a,b,vertex_vals[i],vertex_vals[(i+1)%len(p)]),):
                tri=np.array([centre,u,w]);low=tri.min(0);high=tri.max(0)
                ix=np.flatnonzero((x>=low[0]-1e-10)&(x<=high[0]+1e-10));iy=np.flatnonzero((y>=low[1]-1e-10)&(y<=high[1]+1e-10))
                if not len(ix) or not len(iy):continue
                xx,yy=np.meshgrid(x[ix],y[iy]);d=np.stack((xx-centre[0],yy-centre[1]),axis=-1)
                mat=np.column_stack((u-centre,w-centre));det=np.linalg.det(mat)
                if abs(det)<1e-12:continue
                coeff=d@np.linalg.inv(mat).T;b1,b2=coeff[...,0],coeff[...,1]
                mask=(b1>=-1e-9)&(b2>=-1e-9)&(b1+b2<=1+1e-9)
                block=z[np.ix_(iy,ix)];block[mask]=(v+(vu-v)*b1+(vw-v)*b2)[mask];z[np.ix_(iy,ix)]=block
    return x,y,z,set(cells) if return_ids else len(cells)


def overlay(fig,result,selected,mode,*,maximum,colors,log=True):
    if mode not in MODES:raise ValueError('Unknown contour display mode.')
    if mode==MODES[0]:return fig
    x,y,z,eligible=raster(result['geometry'].elements,selected,ratio=log,return_ids=True)
    n=len(eligible)
    if n and np.isfinite(z).any():
        top=math.log1p(maximum) if log else maximum
        hz=np.log1p(np.maximum(z,0)) if log else z
        t=go.Heatmap(x=x,y=y,z=hz,zmin=0,zmax=top,colorscale=colors,showscale=False,zsmooth=False,hoverinfo='skip',connectgaps=False,name='Display interpolation')
        # Plotly draws heatmaps below SVG polygon fills regardless of data
        # ordering. Remove eligible raw fills and keep only ineligible cells
        # (known but excluded/incomplete) as exact raw fallback polygons.
        fill_name='Element envelope' if log else 'Required steel envelope'
        existing=[t0 for t0 in fig.data if t0.name!=fill_name]
        fig.data=tuple(existing);fig.add_trace(t)
        bins=defaultdict(list)
        limit=math.log(2)/top if log else None
        for elem,p in result['geometry'].elements.items():
            if elem in eligible or elem not in selected.index:continue
            v=float(selected.loc[elem,'Map D/C'])
            if not math.isfinite(v):continue
            u=math.log1p(max(v,0))/top if log else max(v,0)/top
            # Keep pass/fail boundary using the original two-part scale.
            if log:
                limit=math.log(2)/top
                bucket=(min(15,int(u/limit*16)) if v<=1 else 16+min(15,int((u-limit)/(1-limit)*16)))
            else:bucket=min(39,int(u*40))
            p=np.asarray(p);bins[bucket].append(np.vstack((p[:,:2],p[0,:2],[[np.nan,np.nan]])))
        fallback=[]
        for bucket,ps in bins.items():
            xy=np.concatenate(ps)
            if log:frac=(bucket+.5)*limit/16 if bucket<16 else limit+(bucket-16+.5)*(1-limit)/16
            else:frac=(bucket+.5)/40
            fig.add_trace(go.Scatter(x=xy[:,0],y=xy[:,1],mode='lines',fill='toself',fillcolor=sample_colorscale(colors,[frac])[0],line={'width':.2,'color':'rgba(255,255,255,.22)'},hoverinfo='skip',showlegend=False,name=fill_name))
            fallback.append(fig.data[-1])
        heat=next(t0 for t0 in fig.data if t0.name=='Display interpolation')
        fig.data=tuple([heat]+fallback+existing)
    if mode==MODES[2]:
        polys=[np.vstack((np.asarray(p)[:,:2],np.asarray(p)[0,:2],[[np.nan,np.nan]])) for p in result['geometry'].elements.values()]
        xy=np.concatenate(polys);fig.add_trace(go.Scatter(x=xy[:,0],y=xy[:,1],mode='lines',line={'color':'rgba(50,68,85,.30)','width':.5},name='Native mesh',hoverinfo='skip',connectgaps=False))
    fig.update_layout(meta={**(fig.layout.meta or {}),'display_interpolation':True,'interpolated_cells':n,'design_source':'raw element envelope only'})
    return fig


def steel_envelope(result,group,case):
    from .slab_shell56 import element_envelope,ALL_CASES
    selected=element_envelope(result,view=group,case=case).copy(deep=True)
    col=group+' As required (mm²/m)';source=result['rows'];source=source if case==ALL_CASES else source.loc[source.OutputCase.eq(case)]
    retained=source.loc[source[INCLUDED]] if INCLUDED in source else source
    selected['Map D/C']=np.nan
    for elem,rows in retained.groupby('AreaElem'):
        if elem not in selected.index or selected.loc[elem,'Map incomplete'] or selected.loc[elem,'Map unresolved'] or rows[col].isna().any():continue
        r=rows.loc[rows[col].idxmax()]
        if not math.isfinite(float(r[col])):continue
        for k in ('Area','OutputCase','StepType','StepNum','Joint','X (m)','Y (m)'):
            if k in r: selected.loc[elem,k]=r[k]
        selected.loc[elem,'Map D/C']=float(r[col])
    return selected


def steel_figures(result,case,mode,*,isolines=False):
    from concrete_pmm_pro.analysis.slab_shell56 import GROUPS
    selections={g:steel_envelope(result,g,case) for g in GROUPS}
    maximum=max([1.,*(float(s['Map D/C'].max()) for s in selections.values() if s['Map D/C'].notna().any())])
    colors=[[0,'#edf4f7'],[.35,printing.SAFE_FILL],[.65,printing.MID_FILL],[1,'#28577f']]
    elements=result['geometry'].elements;xy=np.concatenate([p[:,:2] for p in elements.values()]);lo,hi=xy.min(0),xy.max(0);pad=np.maximum((hi-lo)*.03,.02)
    out={}
    for group,s in selections.items():
        fig=go.Figure();bins=defaultdict(list);grey=[];hov=[];centres=[]
        for elem,p in elements.items():
            r=s.loc[elem] if elem in s.index else None;v=float(r['Map D/C']) if r is not None else math.nan
            poly=np.vstack((p[:,:2],p[0,:2],[[np.nan,np.nan]]))
            if math.isfinite(v):
                bins[min(39,int(v/maximum*40))].append(poly)
                centres.append(p[:,:2].mean(0));hov.append(f"{escape(str(elem))} · {escape(str(r.OutputCase))} / {escape(str(r.StepType))} / {escape(str(r.get('StepNum','—')))}<br>As required = {v:.1f} mm²/m<br>Joint {escape(str(r.Joint))}")
            else:grey.append(poly)
        for i,ps in bins.items():
            a=np.concatenate(ps);fig.add_trace(go.Scatter(x=a[:,0],y=a[:,1],mode='lines',fill='toself',fillcolor=sample_colorscale(colors,[(i+.5)/40])[0],line={'width':.15,'color':'rgba(255,255,255,.2)'},hoverinfo='skip',showlegend=False,name='Required steel envelope'))
        if grey:
            a=np.concatenate(grey);fig.add_trace(go.Scatter(x=a[:,0],y=a[:,1],mode='lines',fill='toself',fillcolor=printing.UNKNOWN,line={'width':.2,'color':'white'},hoverinfo='skip',showlegend=False,name='Review / missing'))
        if centres:
            a=np.array(centres);fig.add_trace(go.Scatter(x=a[:,0],y=a[:,1],mode='markers',marker={'opacity':0,'size':10},text=hov,hovertemplate='%{text}<extra></extra>',showlegend=False,name='Raw source'))
        known=s.loc[s['Map D/C'].notna()]
        if len(known):
            r=known.loc[known['Map D/C'].idxmax()];fig.add_trace(go.Scatter(x=[r['X (m)']],y=[r['Y (m)']],mode='markers',marker={'symbol':'diamond-open','color':'#111827','size':12},name=f"Max As {r['Map D/C']:.1f}",hovertemplate=f"Raw max {r['Map D/C']:.1f} mm²/m<extra></extra>"))
        fig.add_trace(go.Scatter(x=[None,None],y=[None,None],mode='markers',showlegend=False,hoverinfo='skip',marker={'color':[0,maximum],'cmin':0,'cmax':maximum,'colorscale':colors,'showscale':True,'colorbar':{'title':'mm²/m','thickness':13}}))
        fig.update_layout(template='plotly_white',height=410,title=group,margin={'l':48,'r':70,'t':48,'b':70},xaxis={'title':'Global X (m)','range':[lo[0]-pad[0],hi[0]+pad[0]],'showgrid':False},yaxis={'title':'Global Y (m)','range':[lo[1]-pad[1],hi[1]+pad[1]],'scaleanchor':'x','scaleratio':1,'showgrid':False},legend={'orientation':'h','y':-.2},meta={'quantity':'required As mm²/m','shared_maximum':maximum,'source':'retained raw maximum'})
        overlay(fig,result,s,mode,maximum=maximum,colors=colors,log=False)
        ends=result.get('connections',{}).get('end_zones',{})
        if ends.get('active'):
            a=np.concatenate([np.vstack((p,p[0],[[np.nan,np.nan]])) for p in map(np.asarray,ends['polygons'])]);fig.add_trace(go.Scatter(x=a[:,0],y=a[:,1],mode='lines',fill='toself',fillcolor=printing.UNKNOWN,opacity=.9,line={'width':1,'dash':'dot','color':'#aab4bf'},name='Excluded ends',hoverinfo='skip'))
        if isolines and mode!=MODES[0]:
            from .slab_visualpro128 import add_isolines
            add_isolines(fig,result,s,[maximum*k/5 for k in range(1,5)],ratio=False)
        printing.add_plan_references(fig,result);out[group]=apply_global_plot_readability(fig)
    return out
