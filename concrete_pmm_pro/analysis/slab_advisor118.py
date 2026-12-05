"""Bounded, read-only four-mat catalogue search. Never apply candidate inputs."""
from __future__ import annotations
import math
import numpy as np
import pandas as pd
from . import slab_design66 as directional, slab_shell56 as field
from .slab_connections59 import INCLUDED

VERSION='SLAB.ADVISOR118'
CATALOG=(12,16,20,25,28,32)
STEP=25  # mm, constructible spacing grid
SCOPE=('Directional AASHTO LRFD 9th Edition (2020) section checks and separate nominal N–M field preview. '
       'Fixed imported forces, thickness, materials and outer transverse clear covers; transverse bars outside longitudinal bars. '
       'No combined N–M–V, actual development/laps, crack control, fatigue, punching, interface, local transfer, '
       'load redistribution or full deck acceptance. Excluded or missing records remain unresolved. '
       'Catalogue search is bounded, not a proven optimum; candidate is not applied.')


def candidate_steel(original, diameter, spacing):
    d=np.asarray(diameter,float);s=np.asarray(spacing,float)
    if d.shape!=(4,) or s.shape!=(4,) or not np.isfinite(np.r_[d,s]).all() or min(d)<=0 or min(s)<=0:
        raise ValueError('Four positive finite bar diameters and spacings required')
    # Same exposed-face clear cover; crossing bars touch as COVER38.
    outer=original.centre[2:]-original.diameter[2:]/2
    if min(outer)<=0:raise ValueError('Outer transverse clear cover unavailable')
    centres=np.r_[outer+d[2:]+d[:2]/2,outer+d[2:]/2]
    return field.SlabSteel(np.pi*d*d/4*1000/s,original.fy.copy(),centres,d,s,original.fc)


def key(steel):return tuple(np.r_[steel.diameter,steel.spacing].tolist())


def candidates(accepted,parameters,diameters=CATALOG,baseline=None):
    original=accepted['steel'];yield 'Current',original
    proposal=accepted.get('reinforcement_proposal') or {}
    target=np.asarray(proposal.get('spacing',original.spacing),float)
    if target.shape!=(4,) or not np.isfinite(target).all() or min(target)<=0:raise ValueError('Invalid spacing seed')
    seed=directional.with_spacing(original,target)
    seen={key(original)}
    if key(seed) not in seen:seen.add(key(seed));yield 'Existing spacing proposal',seed
    # A targeted alternative keeps unaffected mats unchanged. The factor is
    # a trial seed, not a strength scaling rule; each candidate is re-solved.
    if baseline and 'field_mat_dc' in baseline:
        m=baseline['mats'];ratios=np.asarray(baseline['field_mat_dc'],float)
        for col in ('Section N–M D/C','Tension-side shear tie D/C','Temperature D/C','Spacing D/C'):
            ratios=np.fmax(ratios,m[col].to_numpy(float))
        affected=np.isfinite(ratios)&(ratios>1+1e-8)
        if affected.any():
            for larger in (False,True):
                d=original.diameter.copy();spacing=original.spacing.copy()
                for i in np.flatnonzero(affected):
                    if larger:
                        options=[db for db in diameters if db>d[i]]
                        if options:d[i]=min(options)
                    target_area=max(seed.area[i],original.area[i]*ratios[i]*1.05)
                    spacing[i]=np.clip(np.floor((np.pi*d[i]**2/4*1000/target_area)/STEP)*STEP,50.,300.)
                steel=candidate_steel(original,d,spacing)
                if key(steel) not in seen:seen.add(key(steel));yield 'Targeted failing mats · '+('larger bar' if larger else 'same bar'),steel
    # Different sizes, preserve independent four-mat area requirements in the seed.
    # This is a deterministic catalogue, not a Cartesian product of every bar.
    for size in diameters:
        for scale in (1.,1.15,.85):
            d=np.full(4,float(size));area=seed.area*scale
            spacing=np.floor((np.pi*d*d/4*1000/area)/STEP)*STEP
            # Avoid arbitrary non-grid sizes and excessive/congested spacing.
            spacing=np.clip(spacing,50.,300.)
            steel=candidate_steel(original,d,spacing)
            if key(steel) not in seen:seen.add(key(steel));yield f'DB{size} family · area seed ×{scale:g}',steel
    # Preserve existing diameters while allowing a more economical / stronger grid.
    for scale in (1.,1.15,.85):
        spacing=np.clip(np.floor(target/scale/STEP)*STEP,50.,300.)
        steel=candidate_steel(original,original.diameter,spacing)
        if key(steel) not in seen:seen.add(key(steel));yield f'Existing diameter family · area seed ×{scale:g}',steel


def evaluate(accepted,steel,parameters,*,store_field=False):
    original=accepted['rows'];native=original.loc[original[INCLUDED]]
    if native.empty:raise ValueError('No retained native records')
    # Use local thickness including excluded records, so changing bar size cannot
    # create an impossible physical layout in an excluded region.
    h=pd.to_numeric(original['Thickness (mm)'],errors='coerce').to_numpy(float)
    if not np.isfinite(h).all() or min(h)<=0:raise ValueError('Incomplete local thickness')
    gap=float(min(h)-(steel.centre[0]+steel.diameter[0]/2+steel.centre[1]+steel.diameter[1]/2))
    if gap<=0:raise ValueError('Top and bottom inner mats overlap')
    spacing=directional.base.clear_spacing(steel,parameters)
    if spacing['Clear spacing status'].eq('FAIL').any():raise ValueError('Minimum clear bar spacing fails')
    checked=directional.evaluate(accepted,steel,parameters)
    summary=checked['summary'];mat=checked['mats']
    maxima=[];governor=None;field_peak=-math.inf;mat_peaks=np.zeros(4);stored_field=[]
    # Bounded chunks: same original concurrent records, no interpolation or
    # mixing extrema from different cases. The field check is independently scoped.
    for i in range(0,len(native),256):
        chunk=native.iloc[i:i+256]
        r=field.section_check(chunk['Thickness (mm)'].to_numpy(float),chunk[['Nx','Ny','Nxy']].to_numpy(float),
            chunk[['Mx','My','Mxy']].to_numpy(float),chunk[['Vx','Vy']].to_numpy(float),steel)
        if store_field:
            cols=['N–M field D/C',*[g+suffix for g in field.GROUPS for suffix in (' As required (mm²/m)',' D/C')]]
            stored_field.append(r[cols].set_axis(chunk.index))
        a=r['N–M field D/C'].to_numpy(float)
        if not np.isfinite(a).all():raise ValueError('Nonfinite field result')
        j=int(np.argmax(a))
        if a[j]>field_peak:
            field_peak=float(a[j]);source=chunk.iloc[j]
            governor={k:source[k] for k in ('AreaElem','Joint','OutputCase','StepType','StepNum','X (m)','Y (m)') if k in source}
        mat_peaks=np.maximum(mat_peaks,r[[g+' D/C' for g in field.GROUPS]].max().to_numpy(float))
    # Never use finite-only filtering to hide infinity or missing statuses.
    known=summary['Max D/C'].to_numpy(float);known=known[~np.isnan(known)]
    if len(known):maxima.append(float(max(known)))
    clear=spacing['Clear spacing D/C'].dropna().to_numpy(float)
    dc=max([field_peak,*maxima,*clear])
    fail=(dc>1+1e-8 or summary.Status.eq('FAIL').any() or mat['Known checks'].eq('FAIL').any())
    unresolved=(accepted.get('incomplete',True) or bool((~original[INCLUDED]).any()) or
        summary.Status.eq('REVIEW').any() or mat['Known checks'].eq('REVIEW').any() or
        spacing['Clear spacing status'].eq('REVIEW').any() or summary['Max D/C'].isna().any())
    return {'status':'Preview FAIL' if fail else 'REVIEW REQUIRED',
        'known_numeric_within_limits':bool(not fail and np.isfinite(dc)), 'unresolved_source_or_component':bool(unresolved),
        'max_dc':dc,'field_dc':field_peak,'field_governor':governor,'field_mat_dc':mat_peaks.tolist(),
        'summary':summary,'mats':mat,'governors':checked['governors'], 'clear_spacing':spacing,
        'native_rechecked':checked['native_rechecked'],'face_rechecked':checked['face_rechecked'],
        'gap_mm':gap,'steel':steel,'applied_to_project':False,'full_deck_acceptance':False,
        **({'stored_field':pd.concat(stored_field)} if store_field else {})}


def search(accepted,parameters,*,diameters=CATALOG,max_trials=24,progress=None):
    if not 1<=max_trials<=24:raise ValueError('Search budget must be 1–24 trials')
    if not diameters or any(d not in CATALOG for d in diameters):raise ValueError('Select supported catalogue diameters')
    # Limit candidate-row operations on very large imports; always check baseline.
    n=len(accepted['rows'])+len(accepted['support_faces']);budget=min(max_trials,max(1,120000//max(n,1)))
    out=[]
    trials=[('Current',accepted['steel'])]
    i=0
    while i<len(trials):
        label,s=trials[i]
        if progress:progress(i/max(len(trials),budget),f'Checking alternative {i+1} (budget {budget})')
        try:r=evaluate(accepted,s,parameters)
        except (ValueError,ArithmeticError) as exc:
            r={'status':'REJECTED / UNAVAILABLE','known_numeric_within_limits':False,'max_dc':math.inf,
               'field_dc':math.nan,'reason':str(exc),'steel':s,'applied_to_project':False,'full_deck_acceptance':False}
        r.update(label=label,trial=i, mass_kg_m2=float(s.area.sum()*.00785),
                 changed_mats=int(np.count_nonzero((s.diameter!=accepted['steel'].diameter)|(s.spacing!=accepted['steel'].spacing))))
        out.append(r)
        if i==0:trials=list(candidates(accepted,parameters,diameters,baseline=r))[:budget]
        i+=1
    # Numerically feasible candidates first; rank by mass, then change count.
    # Failure alternatives ranked by known utilization, never called feasible.
    ranked=sorted(out,key=lambda r:(not r['known_numeric_within_limits'],
        r['mass_kg_m2'] if r['known_numeric_within_limits'] else r['max_dc'],r['changed_mats'],r['trial']))
    if progress:progress(1.,'Alternative screening complete')
    return {'version':VERSION,'trials':out,'ranked':ranked,'scope':SCOPE,'budget':budget,
            'applied_to_project':False,'full_deck_acceptance':False}


def table(study):
    rows=[]
    for r in study['ranked']:
        s=r['steel'];rows.append({'Trial':r['trial'],'Alternative':r['label'],
            **{g:f'DB{d:g}@{p:g}' for g,d,p in zip(field.GROUPS,s.diameter,s.spacing)},
            'Steel kg/m²':r['mass_kg_m2'],'Max known D/C':r['max_dc'],'N–M field D/C':r['field_dc'],
            'Status':r['status'],'Source / component review':r.get('unresolved_source_or_component',True),'Native rows':r.get('native_rechecked',0),'Support-face rows':r.get('face_rechecked',0),
            'Reason':r.get('reason','')})
    return pd.DataFrame(rows)
