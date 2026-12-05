"""Read-only, directional service crack-control screen, AASHTO LRFD 2020.
Separate native service forces; never scale ULS or modify production results.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib, math
import numpy as np
import pandas as pd
from scipy.optimize import root
from concrete_pmm_pro.io import slab_shell_import as imp
from .slab_shell56_geometry import recover, steel_axis_forces
from .slab_shell56 import GROUPS
from .slab_top65 import clear_spacing

VERSION='SLAB.CRACK121'
KSI=6.894757293168; INCH=25.4; ES=200000.; B=1000.
C=700*KSI*INCH
IDS=['Area','AreaElem','Joint']
SCOPE=('AASHTO LRFD 9th (2020) 5.6.7, 5.4.2.4/.6, 5.10.3.1/.2. Conventional normal-weight RC strip; '
       'not empirical deck design (9.7.2). Linear elastic cracked N–M equilibrium, no tensile concrete, no ULS scaling. '
       'Nxy/Mxy, biaxial or direct tension cracking, thermal/restraint not in supplied service loads, fatigue, '
       'local force transfer, durability cover/exposure verification, actual anchorage and owner requirements remain REVIEW. '
       'No full deck acceptance; fixed source forces, no load redistribution. Actual cover retained; no past-practice reduction. '
       'Compression above 0.6fc is flagged for elastic-model review (advisor guard, not a code compression acceptance criterion).')


def service_rows(package, payload, name):
    """Read original CSI forces-only workbook against existing checked geometry."""
    if not package or not package.ready: raise ValueError('Complete current geometry package required')
    digest=hashlib.sha256(payload).hexdigest()
    if digest in package.signature: raise ValueError('Same file as current ULS package; export separate Service combinations')
    new=imp.ShellPackage()
    imp._read_book(payload,name,new)
    if new.errors or set(new.tables)!={'forces'}: raise ValueError('Upload a separate original CSI forces-only workbook: '+'; '.join(new.errors))
    p=deepcopy(package);p.tables['forces']=new.tables['forces'];p.units['forces']=new.units['forces'];p.errors=[];p.summary={}
    imp._validate(p)
    if not p.ready: raise ValueError('Service import blocked: '+'; '.join(p.errors))
    old=package.tables['forces']; fresh=p.tables['forces']
    compare_cols=IDS+['OutputCase','StepType']+list(imp.FORCES)
    if 'StepNum' in old and 'StepNum' in fresh:compare_cols.insert(5,'StepNum')
    if len(old)==len(fresh) and old[compare_cols].sort_values(compare_cols).reset_index(drop=True).equals(fresh[compare_cols].sort_values(compare_cols).reset_index(drop=True)):
        raise ValueError('Service records identical to the ULS bank; verify the Service export')
    g=recover(p)
    raw=p.tables['forces'].loc[p.tables['forces'].Area.isin(set(g.corners.Area))].copy()
    raw=raw.merge(g.corners,on=IDS,how='left',validate='many_to_one')
    if raw['Thickness (mm)'].isna().any():raise ValueError('Service corner geometry unavailable')
    rows=steel_axis_forces(raw,g.parent_axes)
    expected=set(map(tuple,g.corners[IDS].to_numpy()))
    keys=['OutputCase','StepType']+(['StepNum'] if 'StepNum' in rows else [])
    coverage=[]
    for k,r in rows.groupby(keys,dropna=False,sort=False):
        actual=set(map(tuple,r[IDS].to_numpy()))
        coverage.append(dict(zip(keys,k if isinstance(k,tuple) else (k,)))|{'Expected corners':len(expected),'Present corners':len(actual),'Missing corners':len(expected-actual)})
    return rows,pd.DataFrame(coverage)


def elastic_constants(fc):
    if not np.isfinite(fc) or not 0<fc<=15*KSI:raise ValueError('Concrete strength outside normal-weight code scope')
    # C5.4.2.4-1, wc=0.145 kcf; default K1=1, not measured Ec.
    return 2500*(fc/KSI)**.33*KSI,.24*math.sqrt(fc/KSI)*KSI


def strip(h,n,m,steel,top,bottom,ec):
    """N tension positive, M sagging positive. t=y/(h/2), +top.
    Unknown q is Ec*strain (MPa); exact integration over compression interval.
    Equilibrium uses net transformed compression steel (Es-Ec), avoiding
    double-count of displaced concrete; tension steel uses Es.
    """
    z=np.array([1-2*steel.centre[top]/h,-1+2*steel.centre[bottom]/h])
    a=steel.area[[top,bottom]]/(B*h); mat=np.array([np.ones(2),z]).T
    target=np.array([n*1000/(B*h),-m*1e6/(B*h*h/2)])
    def fun(q,jac=False):
        q0,q1=q; lo,hi=-1.,1.
        if abs(q1)<1e-14:
            if q0>=0:lo=hi=0.
        elif q1>0:hi=np.clip(-q0/q1,-1,1)
        else:lo=np.clip(-q0/q1,-1,1)
        # concrete compression integrals (normalised by bh)
        k=np.array([[hi-lo,(hi**2-lo**2)/2],[(hi**2-lo**2)/2,(hi**3-lo**3)/3]])/2
        v=mat@q; mod=ES/ec-(v<0).astype(float)
        tangent=k+mat.T@((a*mod)[:,None]*mat)
        if jac:return tangent
        return tangent@q-target
    # All-steel tensile starting point for direct tension; gross elastic otherwise.
    guess=np.linalg.solve(np.diag([1.,1/3])+mat.T@((a*ES/ec)[:,None]*mat),target)
    sol=root(fun,guess,jac=lambda q:fun(q,True),tol=1e-10)
    res=np.max(abs(fun(sol.x)))
    if not np.isfinite(sol.x).all() or res>1e-8*max(1.,np.max(abs(target))):raise ValueError('Cracked elastic equilibrium did not converge')
    return ES/ec*(mat@sol.x),float(res),float(min(sol.x[0]+sol.x[1],sol.x[0]-sol.x[1]))


def evaluate(rows,steel,parameters,*,exposure=2,coverage=None):
    if exposure not in (1,2):raise ValueError('Select code exposure class 1 or 2')
    if rows.empty:raise ValueError('No Service rows')
    required=['Thickness (mm)','Nx','Ny','Nxy','Mx','My','Mxy']
    if not np.isfinite(rows[required].to_numpy(float)).all():raise ValueError('Missing/nonfinite service actions')
    hmin=float(rows['Thickness (mm)'].min())
    if hmin<=0 or hmin<=steel.centre[0]+steel.diameter[0]/2+steel.centre[1]+steel.diameter[1]/2:raise ValueError('Invalid section or overlapping mats')
    if max(steel.fy)>100*KSI:raise ValueError('Steel outside 100 ksi scope')
    ec,fr=elastic_constants(steel.fc);gamma=1. if exposure==1 else .75
    spacing=clear_spacing(steel,parameters)
    out=[]; cache={}
    for i,r in enumerate(rows.to_dict('records')):
        h=float(r['Thickness (mm)']);ident={k:r[k] for k in IDS+['OutputCase','StepType','StepNum','X (m)','Y (m)'] if k in r}
        cross=abs(r['Nxy'])>1e-8 or abs(r['Mxy'])>1e-8
        for top,bot,nc,mc in ((0,1,'Nx','Mx'),(2,3,'Ny','My')):
            n,m=float(r[nc]),float(r[mc]);gross=np.array([n*1000/(B*h)-6*m*1e6/(B*h*h),n*1000/(B*h)+6*m*1e6/(B*h*h)])
            triggered=gross>.8*fr
            fs=np.zeros(2);res=0.;cstress=0.
            if triggered.any():
                key=(h,n,m,top)
                if key not in cache:cache[key]=strip(h,n,m,steel,top,bot,ec)
                fs,res,cstress=cache[key]
            for j,k in enumerate((top,bot)):
                dc=float(steel.centre[k]);beta=1+dc/(.7*(h-dc));fss=max(0.,float(fs[j]));s=float(steel.spacing[k]);fy=float(steel.fy[k])
                # Keep both the actual fss cap and spacing test; never clip fss.
                active=bool(triggered.any() and (triggered[j] or fss>0));limit=C*gamma/(beta*fss)-2*dc if active and fss>0 else math.inf
                dr=s/limit if limit>0 else math.inf
                fdr=fss/(.6*fy) if active else 0.
                general=s/min(1.5*h,18*INCH,12*INCH if h>36*INCH else math.inf)
                clear=spacing.iloc[k]['Clear spacing D/C'];vals=[general,dr if active else 0.,fdr]
                if not pd.isna(clear):vals.append(float(clear))
                util=max(vals)
                review=(cross or bool((gross>0).all()) or cstress<-.6*steel.fc or (active and fss<=0) or spacing.iloc[k]['Clear spacing status']=='REVIEW')
                status='Preview FAIL' if util>1+1e-9 else 'REVIEW REQUIRED' if review else 'Preview PASS'
                out.append(ident|{'Source row':i,'Mat':GROUPS[k],'Thickness (mm)':h,'N (kN/m)':n,'M (kNm/m)':m,'Gross tension (MPa)':gross[j],
                    'Trigger (MPa)':.8*fr,'Crack spacing required':active,'fss (MPa)':fss if active else math.nan,'fss limit (MPa)':.6*fy,
                    'dc (mm)':dc,'beta_s':beta,'Spacing (mm)':s,'Crack spacing max (mm)':limit if active else math.nan,
                    'Stress D/C':fdr,'Crack spacing D/C':dr if active else 0.,'General spacing D/C':general,'Clear spacing D/C':clear,'D/C':util,'Status':status,
                    'Cross action review':cross,'Direct tension review':bool((gross>0).all()),'Elastic compression review':cstress<-.6*steel.fc,'Residual (MPa)':res})
    table=pd.DataFrame(out);missing=coverage is None or bool(coverage['Missing corners'].gt(0).any())
    fail=bool(table.Status.eq('Preview FAIL').any());worst=table.loc[table['D/C'].idxmax()].to_dict()
    return {'rows':table,'coverage':coverage,'missing_coverage':missing,'max_dc':float(worst['D/C']),'governor':worst,
        'status':'Preview FAIL' if fail else 'REVIEW REQUIRED','steel':steel,'ec':ec,'fr':fr,'exposure':exposure,'full_deck_acceptance':False}


def compare(accepted,service,coverage,parameters,*,exposure=2,candidates=(),baseline_uls_dc=None):
    """Recheck baseline and already ULS-evaluated uniform alternatives; no re-ranking by SLS alone."""
    out=[]
    for label,steel,uls_dc in [('Current',accepted['steel'],baseline_uls_dc),*candidates]:
        try:
            q=evaluate(service,steel,parameters,exposure=exposure,coverage=coverage)
            out.append({'label':label,'result':q,'uls_dc':uls_dc,'status':q['status']})
        except (ValueError,ArithmeticError) as exc:out.append({'label':label,'result':None,'uls_dc':uls_dc,'status':'UNAVAILABLE: '+str(exc)})
    return out
