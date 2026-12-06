"""Small, input-bound I-girder loss worksheet archive (not a solver cache).

The archive is evidence of a completed Calculate-and-use action. Loading or
reporting does not run the solver, change applied Pe, or certify code compliance.
"""
from __future__ import annotations
import hashlib
import json
import math
from collections.abc import Mapping
import pandas as pd

KEY = 'girder_prestress_loss_evidence143'
SNAPSHOT = 'girder_prestress_code_loss_result_input_snapshot'
BASIS = 'girder_prestress_code_loss_result_basis'
SETTINGS = 'girder_prestress_code_loss_settings'
TABLE_KEYS = ('girder_prestress_code_loss_result_table',
              'girder_prestress_code_loss_summary_table',
              'girder_prestress_refined_loss_interval_table',
              'girder_prestress_loss_force_state_table')
# All solver inputs and coefficient-source choices, not transient widgets.
SETTING_KEYS = frozenset('method loss_code_basis fci_MPa fpj_ratio humidity_percent relaxation_class refined_coefficient_source refined_coefficient_preset age_transfer_days age_deck_days final_age_days vs_override_mm Kid Kdf eps_bid_microstrain eps_bdf_microstrain psi_td_ti psi_tf_ti psi_tf_td delta_fcd_source delta_fcdf_source delta_fcd_MPa delta_fcdf_MPa aci_pci_rh_source aci_pci_input_source aci_pci_vs_in aci_pci_volume_surface_ratio_mm aci_pci_kcir aci_pci_kcr aci_pci_ksh aci_pci_fcds_MPa fpy_MPa refined_coefficient_preset_applied'.split())
STRAND_KEYS = ('Group ID','Strand Size','No. Strands','Area/Strand_mm2',
               'y_mm_from_bottom','Pe_transfer/strand_kN','Pe_construction/strand_kN',
               'Pe_eff_final/strand_kN')
FORCE_KEYS = STRAND_KEYS[-3:]
BASES = {'AASHTO LRFD refined','AASHTO LRFD approximate','ACI 318 / PCI-style approximate'}


def _json_value(v):
    if hasattr(v,'model_dump'):
        return _json_value(v.model_dump(mode='json'))
    if isinstance(v, Mapping):
        return {str(k):_json_value(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):
        return [_json_value(x) for x in v]
    if hasattr(v,'item'):
        v=v.item()
    if v is None or isinstance(v,(str,bool)):
        return v
    if isinstance(v,(int,float)):
        return v if math.isfinite(v) else None
    raise TypeError(f'Unsupported loss evidence value: {type(v).__name__}')


def _digest(v):
    def canonical(x):
        if isinstance(x,dict):return {k:canonical(v) for k,v in x.items()}
        if isinstance(x,list):return [canonical(v) for v in x]
        if isinstance(x,(float,int)) and not isinstance(x,bool):return float(x)
        return x
    return hashlib.sha256(json.dumps(canonical(_json_value(v)),sort_keys=True,
        separators=(',',':'),allow_nan=False).encode()).hexdigest()


def settings_for_save(state):
    raw=state.get(SETTINGS)
    return _json_value({k:v for k,v in raw.items() if k in SETTING_KEYS and v is not None}) if isinstance(raw,Mapping) else {}


def binding(state):
    from .girder_prestress_station import active_girder_strand_rows
    from .girder_sls_load_components import system_settings_from_mapping
    from concrete_pmm_pro.data.girder_strand_properties import GIRDER_FPU_MPA,GIRDER_FPY_MPA,GIRDER_EP_MPA
    rows=active_girder_strand_rows(state.get('girder_strand_layout_table'))
    groups=[{k:r.get(k) for k in STRAND_KEYS} for r in rows]
    system=system_settings_from_mapping(state.get('beam_girder_system_settings'))
    concrete=state.get('concrete_material')
    geometry=state.get('section_geometry')
    return _digest({'preset':state.get('section_preset_key'),
        'geometry':geometry,'fc':getattr(concrete,'fc_MPa',None),
        'span':system.span_length_m,'unit_weight':system.concrete_unit_weight_kN_m3,
        'section_length':(state.get('section_parameters') or {}).get('girder_length_mm'),
        'code':state.get('project_design_code') or state.get('design_code'),
        'edition':state.get('project_code_edition') or state.get('code_edition'),
        'steel':[GIRDER_FPU_MPA,GIRDER_FPY_MPA,GIRDER_EP_MPA],
        'groups':groups,'settings':settings_for_save(state)})


def _records(value):
    df=pd.DataFrame(value)
    return _json_value(df.astype(object).where(pd.notna(df),None).to_dict('records'))


def _matches_applied(state, results):
    from .girder_prestress_station import active_girder_strand_rows
    rows=active_girder_strand_rows(state.get('girder_strand_layout_table'))
    try:
        ids=[str(r['Group ID']) for r in rows]
        rids=[str(r['Group ID']) for r in results]
        if not ids or len(ids)!=len(set(ids)) or len(rids)!=len(set(rids)) or set(ids)!=set(rids):return False
        by_id={str(r['Group ID']):r for r in results}
        for row in rows:
            other=by_id[str(row['Group ID'])]
            if int(row['No. Strands']) != int(other['No. strands']):return False
            for k in FORCE_KEYS:
                if not math.isclose(float(row[k]),float(other[k]),rel_tol=1e-9,abs_tol=1e-6):return False
        return True
    except (TypeError,ValueError,KeyError,OverflowError):
        return False


def capture(state):
    """Called only after applying the calculated force rows to the live model."""
    state.pop(KEY,None)
    if state.get('section_preset_key')!='parametric_i_girder':return False
    try:
        snapshot=_json_value(state.get(SNAPSHOT))
        basis=state.get(BASIS)
        tables={k:_records(state.get(k)) for k in TABLE_KEYS}
        if basis not in BASES or not isinstance(snapshot,dict) or snapshot.get('basis')!=basis or not snapshot.get('inputs'):return False
        if not _matches_applied(state,tables[TABLE_KEYS[0]]):return False
        if basis=='AASHTO LRFD refined' and not tables[TABLE_KEYS[2]]:return False
        body={'schema':1,'binding':binding(state),'snapshot':snapshot,'tables':tables,
              'messages':_json_value(state.get('girder_prestress_code_loss_messages') or [])}
        state[KEY]={**body,'sha256':_digest(body)}
        return True
    except (TypeError,ValueError,KeyError,OverflowError):
        return False


def status(state):
    """CURRENT is input identity, NOT engineering acceptance."""
    archive=state.get(KEY)
    if archive is None:return 'MISSING'
    try:
        if not isinstance(archive,dict) or archive.get('schema')!=1:return 'INVALID'
        body={k:v for k,v in archive.items() if k!='sha256'}
        if _digest(body)!=archive.get('sha256'):return 'INVALID'
        snap=archive['snapshot']; tables=archive['tables']
        if snap['basis'] not in BASES or not isinstance(snap['inputs'],dict):return 'INVALID'
        if not isinstance(archive.get('messages'),list):return 'INVALID'
        if not all(isinstance(tables[k],list) and all(isinstance(r,dict) for r in tables[k]) for k in TABLE_KEYS):return 'INVALID'
        if snap['basis']=='AASHTO LRFD refined' and not tables[TABLE_KEYS[2]]:return 'INVALID'
        if archive['binding']!=binding(state) or not _matches_applied(state,tables[TABLE_KEYS[0]]):return 'STALE'
        return 'CURRENT'
    except (TypeError,ValueError,KeyError,OverflowError,AttributeError):
        return 'INVALID'


def restore(state, archive):
    """Never mutate model forces; use archive only if input/force identity matches."""
    if archive is None:return
    state[KEY]=archive
    if status(state)!='CURRENT':return
    state[SNAPSHOT]=archive['snapshot']
    state[BASIS]=archive['snapshot']['basis']
    for k in TABLE_KEYS:state[k]=pd.DataFrame(archive['tables'][k])
    state['girder_prestress_code_loss_messages']=archive['messages']
    state['girder_prestress_code_loss_apply_status']='Applied'
    state['girder_prestress_loss_force_state_apply_status']='Applied'
    state['girder_prestress_active_pe_source']=state[BASIS]


def report_state(state):
    """Archive is authoritative for current evidence; legacy session audits remain historical."""
    s=status(state)
    if s=='MISSING':return state,s
    local=dict(state)
    for k in (*TABLE_KEYS,SNAPSHOT,BASIS):local.pop(k,None)
    if s=='CURRENT':restore(local,state[KEY])
    return local,s


def discard(state):
    state.pop(KEY,None)
    for k in (*TABLE_KEYS[:3],SNAPSHOT,BASIS,'girder_prestress_code_loss_messages',
              'girder_prestress_code_loss_apply_status','girder_prestress_active_pe_source'):
        state.pop(k,None)
