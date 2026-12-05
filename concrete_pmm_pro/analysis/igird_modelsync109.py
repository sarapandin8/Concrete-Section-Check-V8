"""Input-only I-girder coverage audit and deliberate resize helpers.

Never repair CSI stations, steel quantities, cutoffs or anchor evidence from a
load envelope. Legacy already-inconsistent projects get a reviewable proposal.
"""
from __future__ import annotations
from collections.abc import Mapping
import math
import pandas as pd

FLEX = 'igird_flexure_development_settings'
VT = 'igird_longitudinal_development_settings'
SHEAR = 'beam_girder_shear_reinforcement_table'
PAIRS = (('bars_continuous_confirmed','continuous_full_span_confirmed'),
         ('left_bar_anchored','left_end_anchored_confirmed'),
         ('right_bar_anchored','right_end_anchored_confirmed'))
ZONES = ('Left support','Left transition','Midspan','Right transition','Right support')
TOL = 1e-8

def number(v):
    if isinstance(v, bool): return None
    try: v=float(v)
    except (TypeError,ValueError,OverflowError): return None
    return v if math.isfinite(v) else None

def equal(a,b):
    a,b=number(a),number(b)
    return a is not None and b is not None and abs(a-b)<=TOL

def raw(state,key):
    v=state.get(key)
    if not isinstance(v,Mapping): v=(state.get('project_metadata') or {}).get(key)
    return dict(v) if isinstance(v,Mapping) else {}

def shared_flags(state):
    """Do not promote a confirmation absent from either explicitly saved route."""
    f,v=raw(state,FLEX),raw(state,VT)
    return {a: f.get(a) is True and v.get(b) is True for a,b in PAIRS}

def conflicts(state):
    f,v=raw(state,FLEX),raw(state,VT)
    return [a for a,b in PAIRS if a in f and b in v and (f[a] is True)!=(v[b] is True)]

def reconcile(state,flags,reference):
    """Only an explicit engineer action may adopt a common declaration."""
    if any(flags.get(a) is True for a,b in PAIRS) and not str(reference).strip():
        raise ValueError('Drawing/calculation reference required for positive confirmations.')
    f,v=raw(state,FLEX),raw(state,VT)
    for a,b in PAIRS: f[a]=v[b]=flags.get(a) is True
    f['note']=v['note']=str(reference).strip()
    state[FLEX]=f;state[VT]=v
    state['project_metadata']={**dict(state.get('project_metadata') or {}),FLEX:f,VT:v}
    for key in ('igird_flexdep_note','igird_vt_bars_development_note'):state.pop(key,None)

def conservative_conflicts(state, result, *, flexure):
    """Keep legacy one-source behavior; conflicting explicit inputs withhold credit.

    Scope is only I-girder, never a generic beam/column. No mutation on reads.
    """
    if state.get('section_preset_key')!='parametric_i_girder': return result
    for a,b in PAIRS:
        if a in conflicts(state): result[a if flexure else b]=False
    return result

def resize_deck(params,old,new):
    """A deliberate resize only, with exact old full-span and declared continuity.
    Clear affected review evidence, preserve grade/spacing/ld and all offsets.
    """
    p=dict(params); old,new=number(old),number(new)
    if old is None or new is None or min(old,new)<=0 or equal(old,new): return p,[]
    changed=[]
    for face in ('top','bottom'):
        k='deck_long_rebar_'+face+'_'
        if equal(p.get(k+'start_m'),0) and equal(p.get(k+'end_m'),old) and p.get(k+'continuous_confirmed') is True:
            p[k+'end_m']=new;changed.append(face)
            for suffix in ('continuous_confirmed','left_anchored','right_anchored'): p[k+suffix]=False
    return p,changed

def rows(state):
    val=state.get(SHEAR)
    if val is None: val=(state.get('project_metadata') or {}).get(SHEAR,[])
    try:return pd.DataFrame(val).copy(deep=True)
    except (ValueError,TypeError):return pd.DataFrame()

def zone_proposal(frame, old, new):
    """Only recognizable, contiguous five-zone layout. Preserve end-relative lengths.
    No automatic changes to the actual reinforcement schedule.
    """
    old,new=number(old),number(new)
    if old is None or new is None or min(old,new)<=0 or equal(old,new): return None
    if len(frame)!=5 or tuple(frame.get('Zone',[]))!=ZONES: return None
    try: starts=[number(x) for x in frame['x_start_m']]; ends=[number(x) for x in frame['x_end_m']]
    except KeyError: return None
    if any(x is None for x in starts+ends): return None
    if not equal(starts[0],0) or not equal(ends[-1],old) or not all(a<b for a,b in zip(starts,ends)) or not all(equal(a,b) for a,b in zip(ends[:-1],starts[1:])): return None
    delta=new-old
    new_starts=starts[:3]+[starts[3]+delta,starts[4]+delta]
    new_ends=ends[:2]+[ends[2]+delta,ends[3]+delta,new]
    if not all(a<b for a,b in zip(new_starts,new_ends)): return None
    result=frame.copy(deep=True);result['x_start_m']=new_starts;result['x_end_m']=new_ends
    return result

def audit(state,span):
    from .igird_end_sections import cut_ends
    p=state.get('section_parameters') or {};issues=[]; deck=[]
    try: left,right=cut_ends(p,span)
    except (ValueError,TypeError,OverflowError): return {'issues':['Invalid physical girder ends.'], 'deck':[], 'proposal':None,'deck_proposal':None}
    for face in ('top','bottom'):
        k='deck_long_rebar_'+face+'_';dia=number(p.get(k+'diameter_mm'))
        if not dia or dia<0 or not p.get('deck_long_rebar_credit_positive_mn'):continue
        a,b=number(p.get(k+'start_m')),number(p.get(k+'end_m'))
        deck.append((face,a,b))
        if a is None or b is None or a>=b or a<left-TOL or b>right+TOL:
            issues.append(f'Deck {face}: invalid bar interval ({a}, {b}) m; check cutoffs.')
        elif a>left+TOL or b<right-TOL:
            issues.append(f'Deck {face}: bars cover {a:g}–{b:g} m; physical girder {left:g}–{right:g} m. Verify intentional cutoff.')
    frame=rows(state); intervals=[];invalid=0
    for r in frame.to_dict('records'):
        if r.get('Active') is not True: continue
        a,b=number(r.get('x_start_m')),number(r.get('x_end_m'))
        if a is None or b is None or a>=b or a<left-TOL or b>right+TOL: invalid+=1;continue
        intervals.append((a,b))
    if invalid:issues.append(f'{invalid} active shear zone(s) invalid or outside physical girder.')
    cursor=left
    for a,b in sorted(intervals):
        if a>cursor+TOL:issues.append(f'Shear / torsion zone gap: {cursor:g}–{a:g} m.')
        if a<cursor-TOL:issues.append(f'Overlapping active shear zones near x={a:g} m; verify schedule.')
        cursor=max(cursor,b)
    if cursor<right-TOL:issues.append(f'Shear / torsion zone gap: {cursor:g}–{right:g} m.')
    if conflicts(state):issues.append('Flexure and V/T ordinary-bar development declarations disagree. Conflicting credits withheld until common declaration is confirmed.')
    proposal=deck_proposal=None
    # Only a proposal for already-inconsistent saved inputs, never inferred geometry.
    if equal(left,0) and equal(right,span):
        old=number(frame.iloc[-1].get('x_end_m')) if len(frame) else None
        if old is not None:proposal=zone_proposal(frame,old,span)
        if len(deck)==2 and all(equal(a,0) and b is not None and b>0 for _,a,b in deck) and equal(deck[0][2],deck[1][2]) and not equal(deck[0][2],span):
            candidate,changed=resize_deck(p,deck[0][2],span)
            if len(changed)==2: deck_proposal=candidate
    return {'issues':issues,'deck':deck,'proposal':proposal,'deck_proposal':deck_proposal}

def resize_template_zones(state, old, new):
    """Keep recognized template zones tied to the edited model span.

    Custom schedules and already inconsistent imports remain reviewable proposals.
    Preserve all bar quantities, sizes, spacing and material. No anchorage credit.
    """
    frame=rows(state)
    if not len(frame) or not all(
        r.get('Active') is True and str(r.get('Note','')).startswith('Template zone —')
        for r in frame.to_dict('records')):
        return False
    proposal=zone_proposal(frame,old,new)
    if proposal is None:
        return False
    state[SHEAR]=proposal
    state['project_metadata']={**dict(state.get('project_metadata') or {}),SHEAR:proposal.to_dict('records')}
    key='beam_girder_shear_reinforcement_editor_revision'
    state[key]=int(state.get(key,0) or 0)+1
    state.pop('beam_girder_shear_reinforcement_valid',None)
    state['igird_template_zone_resize133']=f'Template stirrup coordinates updated from {old:g} to {new:g} m; verify drawing and recalculate.'
    return True

def adopt_layout(state, span, *, deck=False, shear=False):
    """Explicit layout review action; never auto-confirm anchors or bar development."""
    result=audit(state,span)
    if deck and result['deck_proposal'] is None: raise ValueError('No valid deck proposal.')
    if shear and result['proposal'] is None: raise ValueError('No valid shear proposal.')
    if deck:
        state['section_parameters']=result['deck_proposal']
        # Discard stale widget transport, before the relevant widgets render.
        for face in ('top','bottom'):
            for suffix in ('end_m','continuous_confirmed','left_anchored','right_anchored'):
                state.pop('parametric_i_girder_deck_long_rebar_'+face+'_'+suffix,None)
    if shear:
        frame=result['proposal']
        state[SHEAR]=frame
        state['project_metadata']={**dict(state.get('project_metadata') or {}),SHEAR:frame.to_dict('records')}
        key='beam_girder_shear_reinforcement_editor_revision'
        state[key]=int(state.get(key,0) or 0)+1
        state.pop('beam_girder_shear_reinforcement_valid',None)
    return result

def invalidate_development_on_resize(state,old,new):
    if number(old) is None or number(new) is None or equal(old,new) or min(float(old),float(new))<=0:return
    f,v=raw(state,FLEX),raw(state,VT)
    if not f and not v:return
    for a,b in PAIRS:f[a]=v[b]=False
    if f.get('debonded_service_condition')=='no_tension_confirmed': f['debonded_service_condition']='unknown'
    state[FLEX]=f;state[VT]=v
    state['project_metadata']={**dict(state.get('project_metadata') or {}),FLEX:f,VT:v}
    for k in list(state):
        if str(k).startswith(('igird_modelsync109_decl_', 'igird_flexdep_', 'igird_vt_bars_')):state.pop(k,None)
