"""I-girder span-change review. Store input evidence only, never solver results."""
from __future__ import annotations
import math
from collections.abc import Mapping

KEY = 'igird_loss_span_review110'

def span(state):
    try:
        v = float((state.get('section_parameters') or {})['girder_length_mm']) / 1000
        return v if math.isfinite(v) and v > 0 else None
    except (KeyError, TypeError, ValueError):
        return None

def issue(state):
    if state.get('section_preset_key') != 'parametric_i_girder': return None
    record = state.get(KEY)
    # A known mismatched code-derived Pe must be recalculated, or explicitly
    # superseded by a reviewed manual/percentage application. A bare legacy
    # JSON with force inputs but no solver audit is still treated as before.
    from concrete_pmm_pro.data.girder_strand_properties import recorded_refined_material_issue
    if not isinstance(record, Mapping) or record.get('method') not in {'Manual stage Pe', 'Percentage loss'}:
        material_issue = recorded_refined_material_issue(state)
        if material_issue:
            return material_issue
    from .igird_loss_evidence143 import status
    if status(state) in {'STALE', 'INVALID'}:
        return 'Prestress loss evidence does not match current inputs or stage forces. Recalculate/apply current losses, or review and apply manual forces before Analysis.'
    if not isinstance(record, Mapping): return None  # legacy inputs, provenance not proven
    if record.get('pending') is True or record.get('span_m') != span(state):
        return 'Prestress stage forces require review after girder span or strand layout change. Open Prestress / Losses and calculate/apply current forces before Analysis. Previous Pe values are not approved for the changed model.'
    return None

def invalidate(state, old, new):
    if state.get('section_preset_key') != 'parametric_i_girder': return
    if old is None or new is None or not all(math.isfinite(float(v)) and float(v)>0 for v in (old,new)) or abs(float(old)-float(new)) <= 1e-8:return
    from .girder_prestress_station import active_girder_strand_rows
    if not active_girder_strand_rows(state.get('girder_strand_layout_table')):return
    state[KEY]={'pending':True,'previous_span_m':float(old),'span_m':float(new)}
    clear_runtime(state)

def clear_runtime(state):
    for k in list(state):
        if str(k).startswith(('girder_prestress_code_loss_result_', 'girder_prestress_code_loss_summary_', 'girder_prestress_refined_loss_interval_', 'girder_prestress_code_loss_messages','girder_prestress_loss_force_state_','girder_prestress_code_loss_apply_status','girder_prestress_active_pe_source')):
            state.pop(k,None)

def applied(state, force_table, *, method):
    if state.get('section_preset_key') != 'parametric_i_girder':return
    from .igird_sls105 import require_final_pe
    from .girder_prestress_station import active_girder_strand_rows
    try:
        require_final_pe(state.get('girder_strand_layout_table'), force_table)
        rows=active_girder_strand_rows(force_table)
        if not rows or any(r.get('QA status')!='OK' for r in rows) or span(state) is None:raise ValueError('Force state QA not ready.')
    except (ValueError,TypeError,KeyError):
        # Do not clear a pending review merely because Apply was clicked.
        state[KEY]={'pending':True,'span_m':span(state)}
        return
    state[KEY]={'pending':False,'span_m':span(state),'method':str(method)}
