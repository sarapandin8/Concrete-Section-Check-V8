"""Joint bounded ULS + independent Service screen; no production writes."""
from __future__ import annotations
import math
import numpy as np
import pandas as pd
from . import slab_advisor118 as a, slab_crack121 as c, slab_aashto63 as code, slab_detail120 as detail, slab_design66 as design
from .slab_connections59 import INCLUDED
from .slab_shell56 import GROUPS

VERSION='SLAB.RELEASE130'
SCOPE=('AASHTO LRFD 9th Edition, 2020. Joint directional ULS, nominal N–M field, independent service crack-control and straight development reference; fixed source forces. '
       'Bounded catalogue, not global optimum. Existing zoning may be rechecked on aligned fully developed core grids; no supplemental credit in extension strips. '
       'Actual anchorage, laps, partial bond, fatigue, biaxial cracking, punching, interface, local transfer, owner criteria and global load redistribution remain separate. '
       'No model changes or full deck acceptance. All numerically suitable trials remain REVIEW.')


def coverage_complete(service,coverage):
    if service.empty or coverage is None or coverage.empty:return False
    cols=['Expected corners','Present corners','Missing corners']
    if not set(cols)<=set(coverage):return False
    counts=coverage[cols].apply(pd.to_numeric,errors='coerce').to_numpy(float)
    if not np.isfinite(counts).all() or (counts<0).any() or (counts!=np.floor(counts)).any():return False
    if (counts[:,0]<=0).any() or (counts[:,2]!=0).any() or (counts[:,0]!=counts[:,1]).any() or counts[:,1].sum()!=len(service):return False
    keys=['OutputCase','StepType']+(['StepNum'] if 'StepNum' in service else [])
    ids=c.IDS+keys
    if not set(ids)<=set(service) or not set(keys)<=set(coverage) or service[c.IDS+['OutputCase']].isna().any().any():return False
    if service.duplicated(ids).any() or coverage.duplicated(keys).any():return False
    actual=service.groupby(keys,dropna=False).size().rename('actual').reset_index()
    chk=coverage.merge(actual,on=keys,how='outer',validate='one_to_one')
    if not bool((chk['Present corners']==chk.actual).all()):return False
    # A count match alone cannot prove identical native corner identities.
    groups=[set(map(tuple,g[c.IDS].to_numpy())) for _,g in service.groupby(keys,dropna=False)]
    return bool(groups and all(g==groups[0] for g in groups))


def matching_native_geometry(result, service):
    """Independent force banks must describe the same native physical corners.

    Do not compare case/step names or force values across limit states. A
    corner may recur across cases, but its position and thickness must agree.
    The production importer supplies Area; legacy strip fixtures may omit it.
    """
    native = result['rows']
    keys = ['AreaElem', 'Joint']
    if 'Area' in native:
        keys.insert(0, 'Area')
    geom = ['X (m)', 'Y (m)', 'Thickness (mm)']
    cols = keys + geom
    if native.empty or service.empty or not all(set(cols) <= set(x) for x in (native, service)):
        return False
    def corners(frame):
        x = frame[cols].copy()
        if x[keys].isna().any().any():
            return None
        x[geom] = x[geom].apply(pd.to_numeric, errors='coerce')
        if not np.isfinite(x[geom].to_numpy(float)).all() or (x['Thickness (mm)'] <= 0).any():
            return None
        x = x.drop_duplicates()
        if x.duplicated(keys).any():
            return None
        return x
    a, b = corners(native), corners(service)
    if a is None or b is None or len(a) != len(b):
        return False
    try:
        pair = a.merge(b, on=keys, how='inner', suffixes=('_u', '_s'), validate='one_to_one')
    except (ValueError, TypeError):
        return False
    return len(pair) == len(a) and all(np.allclose(pair[g+'_u'], pair[g+'_s'], rtol=0., atol=1e-8) for g in geom)


def _source_complete(result):
    return not result.get('incomplete',True) and bool(result['rows'][INCLUDED].all())


def _seed(original,mat_dc,base,target):
    """Trial spacing only; no capacity scaling credit; re-solve every layout."""
    ratios=np.asarray(mat_dc,float); affected=ratios>target+1e-10
    if not affected.any():return
    for larger in (False,True):
        d=base.diameter.copy();p=base.spacing.copy()
        for i in np.flatnonzero(affected):
            if larger:
                sizes=[x for x in a.CATALOG if x>d[i]]
                if sizes:d[i]=min(sizes)
            factor=max(1.05, min(4.,ratios[i]/target*1.05))
            area=base.area[i]*factor
            p[i]=min(p[i] if not larger else 300.,np.clip(np.floor((math.pi*d[i]**2/4*1000/area)/a.STEP)*a.STEP,50,300))
        yield ('Service-driven · larger bar' if larger else 'Service-driven · closer spacing'),a.candidate_steel(original,d,p)


def _joint_target_seeds(original, trial, target):
    """Trial seeds, not capacity predictions. Only mat-specific known ratios.
    Concrete shear and unresolved checks are not assumed correctable by rebar.
    """
    u=trial.get('uls')
    if not u or 'service_mat_dc' not in trial:return
    ratios=np.fmax(np.asarray(u['field_mat_dc'],float),trial['service_mat_dc'])
    for col in ('Section N–M D/C','Tension-side shear tie D/C','Temperature D/C','Spacing D/C'):
        ratios=np.fmax(ratios,u['mats'][col].to_numpy(float))
    affected=np.isfinite(ratios)&(ratios>target+1e-10)
    if not affected.any():return
    base=trial['steel']
    for larger in (False,True):
        d=base.diameter.copy();p=base.spacing.copy()
        for i in np.flatnonzero(affected):
            if larger:
                sizes=[v for v in a.CATALOG if v>d[i]]
                if sizes:d[i]=min(sizes)
            area=base.area[i]*max(1.05,min(4.,ratios[i]/target*1.05))
            p[i]=np.clip(np.floor((math.pi*d[i]**2/4*1000/area)/a.STEP)*a.STEP,50,300)
            if not larger:p[i]=min(p[i],base.spacing[i])
        yield ('Joint target · larger bar' if larger else 'Joint target · closer spacing'),a.candidate_steel(original,d,p)


def _trial(result,service,coverage,parameters,steel,label,target,exposure,complete):
    row={'label':label,'steel':steel,'mass_kg_m2':float(steel.area.sum()*.00785),'uls_dc':math.nan,'sls_dc':math.nan,'eligible':False,'status':'UNAVAILABLE','reason':'','scope_review':True,'ld_mm':None,'uls':None,'sls_governor':None,'service_rows':0}
    try:
        u=a.evaluate(result,steel,parameters,store_field=True)
        if label!='Current':u['comparison_field']=u.pop('stored_field')
        row.update(uls=u,uls_dc=u['max_dc'])
        s=c.evaluate(service,steel,parameters,exposure=exposure,coverage=coverage)
        from .slab_code127 import service_evidence
        row['service_components']=service_evidence(s['rows'])
        row.update(sls_dc=s['max_dc'],sls_governor=s['governor'],service_rows=len(s['rows'])//4,
                   service_mat_dc=s['rows'].groupby('Mat')['D/C'].max().reindex(GROUPS).to_numpy(float))
        h=np.r_[result['rows']['Thickness (mm)'].to_numpy(float),service['Thickness (mm)'].to_numpy(float)]
        if len(result['support_faces']):h=np.r_[h,result['support_faces']['Thickness (mm)'].to_numpy(float)]
        ld,_=code.development_reference(h,steel);row['ld_mm']=np.max(ld,axis=0).tolist()
        if not np.isfinite(row['ld_mm']).all():raise ValueError('Development reference unavailable')
        if not all(math.isfinite(row[k]) and row[k]>=0 for k in ('uls_dc','sls_dc')):
            row['status']='UNAVAILABLE';row['reason']='Nonfinite or invalid utilization'
        elif not u['known_numeric_within_limits'] or s['status']=='Preview FAIL':row['status']='Preview FAIL';row['reason']='Known ULS / Service check exceeds limit'
        elif not complete:row['status']='INCOMPLETE / REVIEW';row['reason']='Missing, excluded or mismatched native source coverage'
        elif max(row['uls_dc'],row['sls_dc'])>target+1e-10:row['status']='TARGET NOT MET';row['reason']='Optional utilization target not met'
        else:row['eligible']=True;row['status']='REVIEW REQUIRED';row['reason']='Within known numeric target; actual detailing and excluded mechanisms remain open'
        row['scope_review']=bool(u['unresolved_source_or_component'] or s['rows'].Status.eq('REVIEW REQUIRED').any())
    except (ValueError,KeyError,ArithmeticError,TypeError) as e:row['reason']=str(e)
    return row


def search(result,service,coverage,parameters,*,target=1.,exposure=2,max_trials=24,progress=None,construction=None):
    if not .5<=target<=1 or not 1<=max_trials<=24:raise ValueError('Invalid target or trial budget')
    from . import slab_detailopt129 as build
    construction=build.validate(construction)
    if service.empty:raise ValueError('Independent Service forces required')
    n=len(result['rows'])+len(result['support_faces'])+len(service)
    if n>40000:raise ValueError('Combined source budget exceeded; use a verified smaller design package')
    budget=min(max_trials,max(1,40000//n));complete=coverage_complete(service,coverage) and _source_complete(result) and matching_native_geometry(result,service)
    old=result['steel'];out=[];queue=[('Current',old)];seen={a.key(old)}
    def add(items):
        for label,s in items:
            k=a.key(s)
            if k not in seen:seen.add(k);queue.append((label,s))
    for i in range(budget):
        if i>=len(queue):break
        if progress:progress(i/budget,f'Checking ULS + Service alternative {i+1}')
        label,s=queue[i];r=_trial(result,service,coverage,parameters,s,label,target,exposure,complete);r['trial']=i
        r['changed_mats']=int(np.count_nonzero((s.diameter!=old.diameter)|(s.spacing!=old.spacing)))
        out.append(r)
        if i==0:
            if 'service_mat_dc' in r:add(_seed(old,r['service_mat_dc'],old,target))
            # Reserve early catalogue slots for mat-specific joint target trials.
            add(_joint_target_seeds(old,r,target))
            if construction is not None:add(build.seeds(result,r,target,construction))
            add(a.candidates(result,parameters,baseline=r['uls']))
        # Additional service-driven trial if ULS proposal is insufficient; only
        # append, never replace or silently mutate an already evaluated trial.
        if i>0 and r['uls'] and r['uls']['known_numeric_within_limits'] and 'service_mat_dc' in r:
            add(_seed(old,r['service_mat_dc'],s,target))
    ranked=sorted(out,key=lambda r:(not r['eligible'],r['status']=='UNAVAILABLE',r['mass_kg_m2'] if r['eligible'] else max([v for v in (r['uls_dc'],r['sls_dc']) if not math.isnan(v)] or [math.inf]),r['changed_mats'],r['trial']))
    if progress:progress(1.,'Joint screening complete')
    return {'version':VERSION,'source_fingerprint':result.get('fingerprint'),'trials':out,'ranked':ranked,'complete_coverage':complete,'target':target,'budget':budget,'construction':construction,'scope':SCOPE,'full_deck_acceptance':False,'applied_to_project':False}


def check_zoning(result,service,coverage,parameters,zoning,*,exposure=2,target=1.):
    """Recheck prior ULS zones, NOT a service-driven zoning optimizer.
    Core layouts give no additional bar credit outside the theoretical zone.
    """
    if len(service)>20000:raise ValueError('Zoned service replay budget exceeded')
    d=detail.study(result,zoning,parameters);original=result['steel'];checks=[];covered=set()
    if not service.index.is_unique:raise ValueError('Service source index must be unique')
    for z in zoning['zones']:
        p=original.spacing.copy()
        for i in (0,1):
            if z['steel'].spacing[i]<p[i]-detail.TOL:p[i]/=2
        rr=service.loc[service.AreaElem.isin(z['elements'])]
        if rr.empty or covered.intersection(rr.index):raise ValueError('Incomplete or overlapping Service zone coverage')
        covered.update(rr.index)
        q=c.evaluate(rr,design.with_spacing(original,p),parameters,exposure=exposure,coverage=None)
        checks.append({'From (m)':z['start'],'To (m)':z['end'],'Service known D/C':q['max_dc'],'Service records':len(rr),'Governing source':str(q['governor']),'Status':q['status']})
    if covered!=set(service.index):raise ValueError('Unassigned Service rows')
    # Reject unavailable component values before aggregation: pandas max
    # skips NaN and Python max may mask it depending on order.
    uvals=d['checks']['Max known D/C'].to_numpy(float)
    svals=np.asarray([q['Service known D/C'] for q in checks],float)
    valid=bool(uvals.size and svals.size and np.isfinite(np.r_[uvals,svals]).all() and (np.r_[uvals,svals]>=0).all())
    u=float(uvals.max()) if uvals.size and np.isfinite(uvals).all() and (uvals>=0).all() else math.nan
    s=float(svals.max()) if svals.size and np.isfinite(svals).all() and (svals>=0).all() else math.nan
    complete=coverage_complete(service,coverage) and _source_complete(result) and matching_native_geometry(result,service)
    fail=not d['checks']['Within numeric target'].all() or any(q['Status']=='Preview FAIL' for q in checks)
    eligible=bool(complete and valid and not fail and max(u,s)<=target+1e-10)
    return {'status':'Preview FAIL' if fail else 'UNAVAILABLE / REVIEW' if not valid else 'REVIEW REQUIRED' if eligible else 'INCOMPLETE / TARGET NOT MET','eligible':eligible,'uls_dc':u,'sls_dc':s,'checks':pd.DataFrame(checks),'detail':d,'service_covered':len(covered),'complete_coverage':complete,'full_deck_acceptance':False}


def table(study):
    return pd.DataFrame([{'Trial':r['trial'],'Alternative':r['label'],**{g:f'DB{d:g}@{p:g}' for g,d,p in zip(GROUPS,r['steel'].diameter,r['steel'].spacing)},'kg/m²':r['mass_kg_m2'],'ULS known D/C':r['uls_dc'],'SLS known D/C':r['sls_dc'],'Changed mats':r['changed_mats'],'Service rows':r['service_rows'],'Numeric shortlist':r['eligible'],'Status':r['status'],'Reason':r['reason']} for r in study['ranked']])
