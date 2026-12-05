"""Read-only longitudinal zoning on whole native elements, fixed bar diameters."""
from __future__ import annotations
import math
import numpy as np
import pandas as pd
from . import slab_advisor118 as advisor, slab_design66 as design
from .slab_shell56 import GROUPS
from .slab_connections59 import INCLUDED

VERSION='SLAB.OPTIMIZE119'
SCOPE=('Whole-element, full-width longitudinal bands; fixed bar diameters, covers, material and concurrent actions. '
       'Projected mesh area × nominal mat mass only; no laps, anchorage, cutoff extension, waste, crack control, fatigue, '
       'punching, interface or redistribution. No automatic application or full deck acceptance. '
       'At zone interfaces verify both bar continuity and development; zone boundaries are theoretical, not bar cutoffs. '
       'Missing/excluded source records remain REVIEW. Finite spacing catalogue and partition search, not global optimum.')
TOL=2e-5

def bands(result,min_length=3.,max_bands=6):
    if not math.isfinite(min_length) or min_length<=0 or not 1<=max_bands<=8:raise ValueError('Invalid band controls')
    g=result['geometry']; axes=[np.asarray(v['long'],float)[:2] for v in g.parent_axes.values()]
    if not axes or any(not np.isfinite(x).all() or np.linalg.norm(x)<1e-9 for x in axes):raise ValueError('Longitudinal axis unavailable')
    u=axes[0]/np.linalg.norm(axes[0]);v=np.array([-u[1],u[0]])
    if any(abs(float(u@(x/np.linalg.norm(x))))<1-1e-6 for x in axes):raise ValueError('Zoning requires a common straight longitudinal axis')
    boxes={};areas={}
    for e,p in g.elements.items():
        p=np.asarray(p,float)[:,:2];s=p@u; t=p@v
        if len(p)<3 or not np.isfinite(p).all():raise ValueError('Invalid mesh polygon')
        area=abs(float(s@np.roll(t,-1)-t@np.roll(s,-1)))/2
        if area<=TOL*TOL or np.ptp(s)<=TOL:raise ValueError('Degenerate mesh element')
        boxes[e]=(float(min(s)),float(max(s)));areas[e]=area
    if not boxes:raise ValueError('Mesh unavailable')
    rows=result['rows']; ids=set(rows.AreaElem)
    if ids!=set(boxes):raise ValueError('Mesh/source element coverage differs; zoning withheld')
    if not rows.index.is_unique:raise ValueError('Source index is not unique')
    lo=min(a for a,b in boxes.values());hi=max(b for a,b in boxes.values())
    if hi-lo<min_length-TOL:raise ValueError('Deck shorter than minimum zone length')
    # Only a cut not crossing ANY element interior is eligible.
    ends=sorted(set(b for a,b in boxes.values()))
    cuts=[x for x in ends if lo+min_length-TOL<=x<=hi-min_length+TOL and not any(a+TOL<x<b-TOL for a,b in boxes.values())]
    bounds=[lo]
    n=min(max_bands,max(1,int((hi-lo)/min_length)))
    for i in range(1,n):
        target=lo+(hi-lo)*i/n
        options=[x for x in cuts if x-bounds[-1]>=min_length-TOL and hi-x>=min_length-TOL]
        if options:bounds.append(min(options,key=lambda x:abs(x-target)))
    bounds.append(hi)
    output=[];used=set(); faces=result['support_faces'];facepos=None;faceused=set()
    if len(faces):
        if not faces.index.is_unique:raise ValueError('Support-face index is not unique')
        facepos=faces[['X (m)','Y (m)']].to_numpy(float)@u
        if not np.isfinite(facepos).all() or min(facepos)<lo-TOL or max(facepos)>hi+TOL:raise ValueError('Support-face position outside mesh station range')
    for a,b in zip(bounds,bounds[1:]):
        elem={e for e,(l,h) in boxes.items() if l>=a-TOL and h<=b+TOL}
        if not elem or elem&used:raise ValueError('Ambiguous or empty zone')
        used|=elem
        native=rows.loc[rows.AreaElem.isin(elem)].copy()
        if not native[INCLUDED].any():raise ValueError('Zone has no retained source records')
        # Interface face belongs to both neighboring bands; no omitted face.
        f=faces.loc[(facepos>=a-TOL)&(facepos<=b+TOL)].copy() if facepos is not None else faces.copy()
        faceused.update(f.index)
        output.append({'start':a-lo,'end':b-lo,'elements':elem,'area':sum(areas[e] for e in elem),
            'rows':native,'faces':f})
    if used!=set(boxes) or faceused!=set(faces.index):raise ValueError('Incomplete partition coverage')
    return output


def catalogue(steel):
    # Preserve all existing reinforcement or strengthen it; never remove baseline bars.
    seen=set(); options=[steel.spacing.copy()]
    for factor in (.85,.67,.5):
        s=np.minimum(steel.spacing,np.maximum(50.,np.floor(steel.spacing*factor/25)*25))
        for i in range(4):
            p=steel.spacing.copy();p[i]=s[i];options.append(p)
        options.append(s)
    for p in options:
        k=tuple(p)
        if k not in seen:
            seen.add(k);yield design.with_spacing(steel,p)


def search(result,parameters,*,target=1.,min_length=3.,max_zones=3,progress=None):
    if not .5<=target<=1 or not 1<=max_zones<=4:raise ValueError('Invalid target / zone count')
    bs=bands(result,min_length); ss=list(catalogue(result['steel'])); n=len(bs)
    if (len(result['rows'])+2*len(result['support_faces']))*len(ss)>120000:raise ValueError('Source too large for bounded zoning study')
    evals={}
    for i,b in enumerate(bs):
        local={**result,'rows':b['rows'],'support_faces':b['faces']}
        for j,s in enumerate(ss):
            try:e=advisor.evaluate(local,s,parameters)
            except (ValueError,ArithmeticError) as exc:e={'max_dc':math.inf,'known_numeric_within_limits':False,'reason':str(exc)}
            evals[i,j]=e
        if progress:progress((i+1)/n,f'Checked band {i+1}/{n}')
    mass=np.array([float(s.area.sum()*.00785) for s in ss]);area=np.array([b['area'] for b in bs])
    def feasible(i,k,j):return all(evals[t,j]['known_numeric_within_limits'] and evals[t,j]['max_dc']<=target+1e-10 for t in range(i,k))
    # Enumerate intervals, then DP over contiguous bands with bounded number of zones.
    intervals={}
    for i in range(n):
        for k in range(i+1,n+1):
            js=[j for j in range(len(ss)) if feasible(i,k,j)]
            if js:intervals[i,k]=min(js,key=lambda j:(mass[j],j))
    dp={(0,0):(0.,[])}
    for z in range(1,max_zones+1):
        for k in range(1,n+1):
            options=[]
            for i in range(k):
                if (z-1,i) not in dp or (i,k) not in intervals:continue
                j=intervals[i,k];old,path=dp[z-1,i]
                options.append((old+float(area[i:k].sum())*mass[j],path+[(i,k,j)]))
            if options:dp[z,k]=min(options,key=lambda x:x[0])
    uniform=intervals.get((0,n)); choices=[(z,*dp[z,n]) for z in range(1,max_zones+1) if (z,n) in dp]
    # prefer fewer zones if exactly same weight
    best=min(choices,key=lambda x:(round(x[1],8),x[0])) if choices else None
    zones=[]
    if best:
        for i,k,j in best[2]:
            elements=set.union(*(b['elements'] for b in bs[i:k])); r=result['rows'].loc[result['rows'].AreaElem.isin(elements)]
            fi=set().union(*(set(b['faces'].index) for b in bs[i:k])); f=result['support_faces'].loc[result['support_faces'].index.isin(fi)]
            # Independent merged-zone replay, including all concurrent records and face samples.
            e=advisor.evaluate({**result,'rows':r,'support_faces':f},ss[j],parameters)
            if not e['known_numeric_within_limits'] or e['max_dc']>target+1e-10:raise ValueError('Merged-zone verification failed')
            zones.append({'start':bs[i]['start'],'end':bs[k-1]['end'],'elements':elements,'area':float(area[i:k].sum()),'steel':ss[j],
                'mass':float(area[i:k].sum())*mass[j],'evaluation':e,'source_indices':list(r.index),'face_indices':list(f.index)})
    uniform_eval=None
    if uniform is not None:
        uniform_eval=advisor.evaluate(result,ss[uniform],parameters)
        if not uniform_eval['known_numeric_within_limits'] or uniform_eval['max_dc']>target+1e-10:raise ValueError('Uniform reference verification failed')
    return {'version':VERSION,'zones':zones,'bands':n,'trials':len(ss),'band_evaluations':len(evals),
        'target':target,'scope':SCOPE,'status':'REVIEW REQUIRED' if zones else 'NO FEASIBLE ZONING FOUND',
        'baseline_mass':float(area.sum())*mass[0],'uniform_mass':None if uniform is None else float(area.sum())*mass[uniform],
        'uniform_evaluation':uniform_eval,'uniform_steel':None if uniform is None else ss[uniform],
        'zoned_mass':None if not zones else sum(z['mass'] for z in zones),'applied_to_project':False,'full_deck_acceptance':False}


def table(study):
    return pd.DataFrame([{'Zone':f'Z{i+1:02d}','From (m)':z['start'],'To (m)':z['end'],'Plan area (m²)':z['area'],
        **{g:f'DB{d:g}@{s:g}' for g,d,s in zip(GROUPS,z['steel'].diameter,z['steel'].spacing)},
        'Steel (kg)':z['mass'],'Max known D/C':z['evaluation']['max_dc'],'Native rows':z['evaluation']['native_rechecked'],
        'Support-face rows':z['evaluation']['face_rechecked'],'Status':'REVIEW REQUIRED'} for i,z in enumerate(study['zones'])])
