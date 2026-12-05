"""Read-only decision summary of already evaluated joint uniform layouts."""
from __future__ import annotations
import math
import pandas as pd
from .slab_shell56 import GROUPS
from .slab_integrated122 import VERSION


def options(study):
    """Distinct preference views; never infer acceptance from a D/C alone."""
    if study.get('version')!=VERSION or not study.get('complete_coverage'):
        return pd.DataFrame()
    target=float(study['target'])
    good=[]
    for r in study['trials']:
        if not r.get('eligible') or r.get('status')!='REVIEW REQUIRED':continue
        if not all(math.isfinite(r[k]) and r[k]>=0 for k in ('uls_dc','sls_dc','mass_kg_m2')):continue
        if max(r['uls_dc'],r['sls_dc'])>target+1e-10:continue
        good.append(r)
    if not good:return pd.DataFrame()
    dc=lambda r:max(r['uls_dc'],r['sls_dc'])
    mass=lambda r:r['mass_kg_m2']
    change=lambda r:r['changed_mats']
    choices=[('Minimum steel',lambda r:(mass(r),change(r),dc(r),r['trial'])),
             ('Minimum changed mats',lambda r:(change(r),mass(r),dc(r),r['trial'])),
             ('Greater reserve',lambda r:(dc(r),change(r),mass(r),r['trial']))]
    out={}
    for label,key in choices:
        r=min(good,key=key);i=r['trial']
        if i in out:out[i]['Preference']+=' / '+label;continue
        s=r['steel'];out[i]={'Preference':label,'Trial':i,
            **{g:f'DB{d:g}@{p:g}' for g,d,p in zip(GROUPS,s.diameter,s.spacing)},
            'Steel (kg/m²)':mass(r),'Changed mats':change(r),'ULS D/C':r['uls_dc'],'SLS D/C':r['sls_dc'],
            'Controlling known limit state':'ULS' if r['uls_dc']>=r['sls_dc'] else 'SLS',
            'Status':'REVIEW REQUIRED'}
    return pd.DataFrame(out.values())
