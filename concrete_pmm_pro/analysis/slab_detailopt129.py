"""Construction preferences for solver-tested layouts, not additional code limits.
No cost estimate, BBS, actual lap or anchorage credit. Runtime-only.
"""
from __future__ import annotations
import math
import numpy as np
import pandas as pd
from . import slab_advisor118 as a, slab_detail120 as detail
from .slab_shell56 import GROUPS

DEFAULT=(100,2,2) # spacing mm, distinct diameters, distinct spacings
SCOPE=('Construction preferences only; not AASHTO limits. Nominal steel includes supplemental extension where applicable, excludes actual laps, hooks, waste and labour. '
       'No final detailing or construction approval; all eligible alternatives remain REVIEW REQUIRED.')


def validate(preferences):
    if preferences is None:return None
    if not isinstance(preferences,(tuple,list)) or len(preferences)!=3:raise ValueError('Three construction preferences required')
    p,d,s=preferences
    if p not in range(50,301,25) or d not in range(1,5) or s not in range(1,5):raise ValueError('Invalid construction preferences')
    return int(p),int(d),int(s)


def metrics(diameters,spacings,prefs):
    p,d,s=validate(prefs)
    ds=np.asarray(diameters,float);ps=np.asarray(spacings,float)
    if not ds.size or not ps.size or not np.isfinite(np.r_[ds,ps]).all() or min(ds)<=0 or min(ps)<=0:raise ValueError('Invalid reinforcement grid')
    nd=len(set(ds));ns=len(set(ps));minimum=float(min(ps));reasons=[]
    if minimum<p-1e-8:reasons.append(f'Spacing below {p} mm')
    if nd>d:reasons.append(f'More than {d} bar sizes')
    if ns>s:reasons.append(f'More than {s} spacing types')
    return nd,ns,minimum,'; '.join(reasons)


def seeds(result,base,target,prefs):
    """Bounded preference-first seeds; areas only guide trial generation.
    Every yielded candidate must be evaluated by the existing joint solver.
    """
    pmin,nd,ns=validate(prefs);old=result['steel'];u=base.get('uls')
    if not u or 'service_mat_dc' not in base:return
    ratios=np.fmax(np.asarray(u['field_mat_dc'],float),base['service_mat_dc'])
    for col in ('Section N–M D/C','Tension-side shear tie D/C','Temperature D/C','Spacing D/C'):
        ratios=np.fmax(ratios,u['mats'][col].to_numpy(float))
    # Preserve base steel on non-controlling mats; seed stronger controlling mats.
    if not np.isfinite(ratios).all():return
    area=old.area*np.maximum(1.,np.minimum(4.,ratios/target*1.05))
    grids=[]; seen=set()
    families=[old.diameter.copy()]+[np.full(4,float(d)) for d in a.CATALOG]
    # Targeted larger bars with existing spacing preference, no size reduction.
    for i in range(4):
        if ratios[i]<=target:continue
        for d in a.CATALOG:
            if d>old.diameter[i]:
                ds=old.diameter.copy();ds[i]=d;families.append(ds)
    for ds in families:
        if len(set(ds))>nd:continue
        raw=np.clip(np.floor((np.pi*ds**2/4*1000/area)/a.STEP)*a.STEP,pmin,300)
        # Select common pitches from the seed. Tighten to a supported pitch
        # rather than interpolate or infer a strength gain.
        pitches=sorted(set(raw))
        from itertools import combinations
        for k in range(1,min(ns,len(pitches))+1):
            for group in combinations(pitches,k):
                if group[0]!=pitches[0]:continue
                ps=np.array([max(v for v in group if v<=r) for r in raw])
                steel=a.candidate_steel(old,ds,ps);key=a.key(steel)
                if key==a.key(old) or key in seen:continue
                seen.add(key)
                if metrics(ds,ps,prefs)[3]:continue
                # Prefer small nominal area, then few changed mats. No solver
                # eligibility inferred from this heuristic ordering.
                deficit=float(np.sum(np.maximum(0,1-steel.area/area)))
                changes=int(np.count_nonzero((ds!=old.diameter)|(ps!=old.spacing)))
                grids.append((deficit,float(steel.area.sum()),changes,key,steel))
    # Reserve at most eight trials for this preference catalogue.
    for *_,steel in sorted(grids,key=lambda q:q[:4])[:8]:yield 'Construction preference seed',steel


def compare(result,study,zone=None,preferences=DEFAULT):
    """Compare retained numeric evidence; no solver calls and no model writes."""
    from .slab_integrated122 import VERSION
    prefs=validate(preferences)
    if (study.get('version')!=VERSION or not study.get('complete_coverage') or
        not result.get('fingerprint') or study.get('source_fingerprint')!=result['fingerprint']):return pd.DataFrame()
    target=float(study['target'])
    if not .5<=target<=1:return pd.DataFrame()
    try:L,W,*_=detail._rectangle(result);area=L*W
    except (ValueError,KeyError,TypeError,AttributeError,ArithmeticError):area=None
    rows=[]
    def add(name,ds,ps,u,s,mass,kg,ld,source_status,extension=0.,edge=False,layout=None):
        if not all(math.isfinite(v) and v>=0 for v in (u,s,mass)) or max(u,s)>target+1e-10 or source_status!='REVIEW REQUIRED':return
        nd,ns,p,reason=metrics(ds,ps,prefs)
        rows.append({'Alternative':name,**(layout or {}),'Bar sizes':nd,'Spacing types':ns,'Min spacing (mm)':p,'Steel (kg/m²)':mass,'Nominal kg':kg,
            'Supplemental kg incl. extensions':extension,'Straight ld reference (mm)':ld,'ULS D/C':u,'SLS D/C':s,'Preferences met':not reason,
            'Preference issue':reason,'Edge / clipped extension flagged':edge,'ld basis':'Supplemental mats only' if name=='Continuous + supplemental' else 'All mats','Status':'REVIEW REQUIRED'})
    for r in study['trials']:
        if not r.get('eligible'):continue
        s=r['steel'];m=float(s.area.sum()*.00785)
        if not math.isclose(m,r['mass_kg_m2'],rel_tol=1e-8):continue
        ld=r.get('ld_mm')
        if ld is None or len(ld)!=4 or not np.isfinite(ld).all() or min(ld)<=0:continue
        add(f"Trial {r['trial']}",s.diameter,s.spacing,r['uls_dc'],r['sls_dc'],m,m*area if area is not None else math.nan,max(ld),r['status'],layout={g:f'DB{db:g}@{p:g}' for g,db,p in zip(GROUPS,s.diameter,s.spacing)})
    if zone and zone.get('eligible') and zone.get('complete_coverage') and area is not None and zone.get('service_covered')==study['trials'][0].get('service_rows'):
        d=zone['detail'];schedule=d['schedule'];old=result['steel']
        # Both studies must cover the same deck. No zone mass comparison for
        # missing geometry or inconsistent quantities.
        if math.isclose(d['length']*d['width'],area,rel_tol=1e-8) and math.isclose(d['detail_mass'],d['base_mass']+d['extra_mass'],rel_tol=1e-8) and d['native_covered']==len(result['rows']):
            ps=list(old.spacing)+list(schedule['Combined spacing (mm)']) if not schedule.empty else list(old.spacing)
            ld=float(schedule['ld reference (mm)'].max()) if not schedule.empty else math.nan
            add('Continuous + supplemental',old.diameter,ps,zone['uls_dc'],zone['sls_dc'],d['detail_mass']/area,d['detail_mass'],ld,zone['status'],d['extra_mass'],bool(not schedule.empty and schedule['Edge / anchorage review'].any()),layout={g:f'DB{db:g}@{p:g}'+(' + local supplemental' if not schedule.empty and g in set(schedule['Mat']) else '') for g,db,p in zip(GROUPS,old.diameter,old.spacing)})
    if not rows:return pd.DataFrame()
    t=pd.DataFrame(rows).sort_values(['Preferences met','Steel (kg/m²)','Bar sizes','Spacing types','Alternative'],ascending=[False,True,True,True,True]).reset_index(drop=True)
    t['Decision']='Outside construction preferences';good=t[t['Preferences met']]
    if not good.empty:
        t.loc[good.index,'Decision']='Within preferences'
        t.loc[good.index[0],'Decision']='Least nominal steel'
        simple=good.sort_values(['Bar sizes','Spacing types','Min spacing (mm)','Steel (kg/m²)','Alternative'],ascending=[True,True,False,True,True]).index[0]
        t.loc[simple,'Decision']='Least nominal steel / Simple grid' if simple==good.index[0] else 'Simple grid'
    return t
