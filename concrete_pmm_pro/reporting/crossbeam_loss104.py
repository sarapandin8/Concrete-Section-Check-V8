"""Session-only evidence of already calculated friction/seating component previews.
No solver is called here; the production loss page remains the only producer.
Never a source for analysis or final effective prestress adoption.
"""
from collections.abc import Mapping
from copy import deepcopy
from math import isfinite
from concrete_pmm_pro.crossbeam import prestress_loss as loss
from concrete_pmm_pro.visualization.crossbeam_loss import _anchorage_force_profile_figure
from .crossbeam_tendon103 import SOURCE_KEYS
from .source_digest import source_digest

SNAPSHOT_KEY = '_report_crossbeam_loss_preview104'
SETTINGS = {
    'internal_mu': loss.CB_LOSS_INTERNAL_MU_KEY,
    'internal_k_per_m': loss.CB_LOSS_INTERNAL_K_PER_M_KEY,
    'external_deviator_mu': loss.CB_LOSS_EXTERNAL_MU_KEY,
    'external_inadvertent_angle_rad': loss.CB_LOSS_EXTERNAL_INADVERTENT_ANGLE_KEY,
    'anchorage_set_mm': loss.CB_LOSS_ANCHORAGE_SET_MM_KEY,
    'ep_mpa': loss.CB_LOSS_EP_MPA_KEY,
}

def settings(state):
    defaults = loss.default_crossbeam_prestress_loss_settings()
    normalized = loss.normalize_crossbeam_prestress_loss_settings({name:state.get(key,defaults[name]) for name,key in SETTINGS.items()})
    return {name:normalized[name] for name in SETTINGS}

def input_signature(state):
    return source_digest({'inputs':{key:state.get(key) for key in SOURCE_KEYS},'settings':settings(state)})

def capture(state, *, length_m, assumptions, friction_rows, station_rows, end_rows, friction_summary, anchorage_summary):
    """Called only in the native loss workspace, with its actual component results."""
    try:
        if float(state.get(SOURCE_KEYS[0])) != float(length_m): return None
        adopted = {k:assumptions[k] for k in SETTINGS}
        if adopted != settings(state): return None
        payload = deepcopy(dict(length_m=length_m, assumptions=adopted, friction_rows=friction_rows,
            station_rows=station_rows,end_rows=end_rows,friction_summary=friction_summary,anchorage_summary=anchorage_summary))
        return {'input_signature':input_signature(state),'payload':payload,'payload_signature':source_digest(payload)}
    except (TypeError,ValueError,KeyError,OverflowError): return None

def prepare(state):
    """Return only complete, current and source-qualified component previews."""
    def blocked(reason): return None,reason
    record=state.get(SNAPSHOT_KEY)
    if not isinstance(record,Mapping): return blocked('Open the native Prestress Loss workspace to generate current component-preview evidence.')
    try:
        if record.get('input_signature')!=input_signature(state): return blocked('Prestress-loss component evidence is stale; revisit Prestress Loss.')
        p=record['payload']
        if record.get('payload_signature')!=source_digest(p): return blocked('Prestress-loss evidence integrity mismatch.')
        if p['assumptions']!=settings(state): return blocked('Loss assumptions differ from current inputs.')
        length=float(p['length_m'])
        if not isfinite(length) or length<=0 or length!=float(state.get(SOURCE_KEYS[0])): return blocked('Invalid member length.')
        system=state.get(SOURCE_KEYS[4]) or []
        ids=[r['Tendon ID'] for r in system if r.get('Active') is True]
        if not ids or len(ids)!=len(set(ids)): return blocked('Active tendon identity is incomplete or ambiguous.')
        fs,ans=p['friction_summary'],p['anchorage_summary']
        if fs.get('value') not in {'LOSS READY','LOSS READY + NOTES'} or fs.get('blocking_issues') or ans.get('value')!='PREVIEW READY' or ans.get('blocking_issues'):
            return blocked('Native component source gates require review.')
        if ans.get('active_seating_end_count')!=ans.get('calculated_end_count'): return blocked('Seating-end coverage incomplete.')
        station_rows, end_rows, friction_rows=(p[k] for k in ('station_rows','end_rows','friction_rows'))
        def active(rows): return [r for r in rows if r.get('Active') is True]
        stations,ends,frictions=map(active,(station_rows,end_rows,friction_rows))
        if any(set(r['Tendon ID'] for r in rows)!=set(ids) for rows in (stations,ends,frictions)): return blocked('Active tendon coverage mismatch.')
        def num(row,key):
            v=float(row[key]);
            if not isfinite(v): raise ValueError(key)
            return v
        force_keys=('Pj (kN)','P after friction (kN)')
        for tid in ids:
            ss=[r for r in stations if r['Tendon ID']==tid]; ff=[r for r in frictions if r['Tendon ID']==tid]; ee=[r for r in ends if r['Tendon ID']==tid]
            xx=[round(num(r,'s (m)'),9) for r in ss]; fx=[round(num(r,'s (m)'),9) for r in ff]
            if len(xx)<2 or len(xx)!=len(set(xx)) or sorted(xx)!=sorted(fx) or min(xx)!=0 or abs(max(xx)-length)>1e-8: return blocked('Missing or ambiguous full-span stations: '+tid)
            by_x={round(num(r,'s (m)'),9):r for r in ff}
            for r,x in zip(ss,xx):
                ref=by_x[x]
                if r.get('Status') not in {'LOSS READY','LOSS READY + NOTE'} or not str(r.get('Anchorage-set status')).startswith('PREVIEW READY') or ref.get('Status') not in {'LOSS READY','LOSS READY + NOTE'}: return blocked('Station source gate blocked: '+tid)
                if any(num(r,k)!=num(ref,k) for k in force_keys): return blocked('Friction source differs from seating source: '+tid)
                pj,fr,seat=(num(r,k) for k in (*force_keys,'P after anchorage set (kN)'))
                if pj<=0 or fr<0 or seat<0 or fr>pj+1e-6 or seat>fr+1e-6: return blocked('Invalid stored force sequence: '+tid)
            route=next(r for r in system if r['Tendon ID']==tid).get('Jacking end')
            expected={'Left','Right'} if route=='Both' else {route}
            if expected not in ({'Left'},{'Right'},{'Left','Right'}) or len(ee)!=len(expected) or {r.get('Seating end') for r in ee}!=expected: return blocked('Seating route mismatch: '+tid)
            for r in ee:
                if not str(r.get('Status')).startswith('PREVIEW READY') or r.get('Blocking issue'): return blocked('Seating source gate blocked: '+tid)
                for k in ('Affected length (m)','Neutral point s (m)'):
                    if r.get(k) is not None and not 0<=num(r,k)<=length: return blocked('Invalid seating marker: '+tid)
        return (p,ids,stations,ends,frictions),''
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as exc: return blocked('Invalid component evidence: '+str(exc))

def signature(state):
    return source_digest(state.get(SNAPSHOT_KEY))

def render(state,spec):
    if spec.get('source_signature')!=signature(state): return None
    prepared,_=prepare(state)
    if prepared is None: return None
    p,ids,stations,ends,_=prepared
    tid=spec.get('tendon_id')
    if tid not in ids: return None
    return _anchorage_force_profile_figure(stations,ends,tendon_id=tid,length_m=p['length_m'])
