"""Read-only code-aware triage of stored integrated trial evidence.
No resistance changes, geometry trials, automatic relaxation, or solver calls.
"""
from __future__ import annotations
import math
import pandas as pd
from .slab_integrated122 import VERSION

SERVICE = {
    'Stress D/C': ('Service steel stress', '5.6.7', 'Increase tension-mat area; compare closer spacing and larger bars.', 'Exposure class cannot relax the 0.60fy stress cap.'),
    'Crack spacing D/C': ('Service crack spacing', '5.6.7', 'Reduce spacing; recheck stress and cover at actual mat depth.', 'Class 1/2 or alternate exposure factor requires Owner criteria; never change to obtain a pass.'),
    'General spacing D/C': ('Service maximum spacing', '5.10.3.2 / 5.10.6', 'Reduce spacing; retain required area.', 'A crack-spacing exemption does not waive general spacing.'),
    'Clear spacing D/C': ('Service clear spacing', '5.10.3.1.1', 'Try smaller bars or wider spacing; recheck strength and service.', 'Verify actual aggregate size; do not reduce clear cover or aggregate assumptions without evidence.'),
}
ULS = {
    'Shear': ('5.7.3.2–5.7.3.4', 'Review support/load geometry and section depth; study concrete strength or shear reinforcement using an applicable route.', 'Critical section at face or dv depends on load/reaction conditions; no automatic dv shift. Geometry/material changes require refreshed structural forces.'),
    'Direct N–M': ('5.6.2 / 5.6.3.2.5', 'Strengthen governing tension mat; check both mats at actual depth.', 'Thickness, strength or stiffness changes require renewed structural analysis.'),
    'Flexural minimum': ('5.6.3.3', 'Resolve exact cracking-moment branch before increasing reinforcement.', 'Existing solver uses sufficient gamma3=1 or 1.33Mu proof. Check applicable specified steel grade and cracking moment; a failed sufficient proof is REVIEW, not a code failure.'),
    'Flexural shear tie': ('5.7.3.5', 'Increase developed tension-side reinforcement; review available anchorage.', 'Required straight development length is not proof of anchorage; no unverified shear reinforcement credit.'),
    'Temperature minimum': ('5.10.6', 'Increase area in deficient face/direction.', 'Temperature steel is a minimum, not an amount to add to strength steel automatically.'),
    'Bar spacing': ('5.10.3.2 / 5.10.6', 'Reduce bar spacing and recheck actual layout.', 'Do not waive maximum spacing using an area-only check.'),
}


def service_evidence(frame):
    """At most four independent component governors, not a synthetic vector."""
    out={}
    for col in SERVICE:
        if col not in frame:continue
        v=pd.to_numeric(frame[col],errors='coerce')
        if v.notna().any():
            row=frame.loc[v.idxmax()]
            out[col]={k:row[k] for k in ('Mat','Area','AreaElem','Joint','OutputCase','StepType','StepNum','X (m)','Y (m)',col) if k in row}
    return out


def _source(row):
    return ' · '.join(str(row[k]) for k in ('Mat','AreaElem','Joint','OutputCase','StepType','StepNum') if k in row and pd.notna(row[k]) and str(row[k]))


def _checks(trial):
    u=trial.get('uls') or {};out={}
    for r in u.get('summary',pd.DataFrame()).to_dict('records'):
        name=r['Check'];basis=ULS.get(name.split(' · ')[0]);
        if basis:out[name]=(r['Max D/C'],r['Status'],_source(dict(r,OutputCase=r.get('Case'),StepType=r.get('Step'))),*basis)
    if 'field_dc' in u:
        out['N–M field preview']=(u['field_dc'], 'FAIL' if u['field_dc']>1 else 'REVIEW',_source(u.get('field_governor') or {}),'Nominal field preview; 5.6 sectional checks separate','Review concurrent membrane/bending demand and reinforce controlling mat.','Field preview does not certify Nxy/Mxy transfer or biaxial behaviour.')
    for col,r in trial.get('service_components',{}).items():
        if col not in SERVICE:continue
        name,article,action,condition=SERVICE[col];v=r[col]
        out[name]=(v,'FAIL' if v>1+1e-9 else 'NUMERIC',_source(r),article,action,condition)
    return out


def _number(v):
    try:return float(v)
    except (ValueError,TypeError):return math.nan


def diagnose(study,trial_id=0):
    """Explain selected stored layout and compare only actually evaluated eligible trials."""
    if study.get('version')!=VERSION:return pd.DataFrame()
    trials=study.get('trials',[]);trial=next((r for r in trials if r['trial']==trial_id),None)
    if trial is None:return pd.DataFrame()
    target=float(study['target']);complete=bool(study.get('complete_coverage'))
    out=[]
    def add(check,status,dc,source,article,action,condition,alternative='—',after=math.nan,priority=1):
        out.append({'Priority':priority,'Check':check,'Finding':status,'D/C':dc,'Source':source,'Code basis':article,'Next action':action,'Conditions / limitations':condition,'Tested alternative':alternative,'Alternative D/C':after})
    if not complete:add('Source compatibility','SOURCE BLOCKED',math.nan,'','Input coverage gate','Resolve missing/excluded/mismatched native records.','No numerical shortlist until source coverage is complete.',priority=0)
    if trial.get('status')=='UNAVAILABLE':
        reason=str(trial.get('reason') or 'Inspect calculation inputs.')
        if reason=='Minimum clear bar spacing fails':
            add('Trial clear spacing','Preview FAIL',math.nan,'','5.10.3.1.1','Use smaller bars or wider spacing; recheck all limit states.',reason+'; no solver credit for rejected layout.',priority=0)
        else:
            add('Trial evaluation','UNAVAILABLE',math.nan,'','Solver / detailing gate',reason,'No feasibility inferred from partial results.',priority=0)
    candidates=[]
    if complete:
        for r in trials:
            if not r.get('eligible') or r.get('status')!='REVIEW REQUIRED':continue
            if not all(math.isfinite(_number(r.get(k))) and 0<=_number(r[k]) for k in ('uls_dc','sls_dc','mass_kg_m2')):continue
            if max(r['uls_dc'],r['sls_dc'])>target+1e-10:continue
            candidates.append(r)
    for name,(v,status,source,article,action,condition) in _checks(trial).items():
        dc=_number(v)
        if status=='FAIL' or dc>1+1e-8:finding='Preview FAIL';priority=1
        elif math.isfinite(dc) and dc>target+1e-10:finding='TARGET NOT MET';priority=2
        elif status=='REVIEW' or not math.isfinite(dc):
            finding='REVIEW REQUIRED';priority=3
            if source:source='Known numeric governor (not review witness): '+source
        else:continue
        choices=[]
        # Do not imply a trial resolves a nonnumeric code review or source gap.
        if finding!='REVIEW REQUIRED':
            for r in candidates:
                x=_checks(r).get(name)
                if x is None:continue
                a=_number(x[0]);
                if math.isfinite(a) and 0<=a<=target+1e-10 and x[1]!='FAIL':choices.append((r,a))
        if choices:
            r,a=min(choices,key=lambda t:(t[0]['changed_mats'],t[0]['mass_kg_m2'],t[1],t[0]['trial']))
            alternative=f"Trial {r['trial']} · numeric only"
        else:alternative='—';a=math.nan
        add(name,finding,dc,source,article,action,condition,alternative,a,priority)
    if not trial.get('service_components'):
        add('Service component evidence','REVIEW REQUIRED',math.nan,'','5.6.7','Rerun integrated analysis to obtain component governors.','Do not infer steel stress or crack-spacing compliance from a missing result.',priority=3)
    add('Outstanding engineering scope','REVIEW REQUIRED',math.nan,'','5.10.8.2.1 / separate checks','Verify anchorage, laps, fatigue, punching, interface and local transfer.','Biaxial cracking and project-specific acceptance remain separate; no full deck certification.',priority=4)
    return pd.DataFrame(out).sort_values(['Priority','Check'],kind='stable').reset_index(drop=True)
