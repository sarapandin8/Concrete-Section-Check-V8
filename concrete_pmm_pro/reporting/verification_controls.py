"""Read-only adapters to existing Analysis decision helpers; no solver calls."""
from __future__ import annotations
import math
import pandas as pd


def beam_decision(ap, check, data, current_frames):
    """Use the same selected decision row as generic Beam/Girder Analysis.

    Pass only fingerprint-accepted source frames to the combined source gate.
    Distinguish interaction status from acceptance and retain the source row.
    Reset positional index for selectors that use idxmax/loc on imported rows.
    """
    rows = data.reset_index(drop=True)
    reason = ''
    if check == 'Shear':
        decision = ap._beam_uls_shear_decision_summary(rows)
        row = decision.get('row') or {}
        status = str(decision.get('status') or 'REVIEW')
        reason = str(decision.get('reason') or '')
        utilization = ap._beam_uls_shear_utilization_display(row) if row else ''
    else:
        selector = {'Flexure': ap._beam_uls_governing_flexure_preview_row,
                    'Torsion': ap._beam_uls_governing_torsion_row,
                    'Shear + Torsion': ap._beam_uls_governing_combined_vt_row}[check]
        row = selector(rows) or {}
        status = str(row.get('Status') or 'REVIEW')
        utilization = str(row.get('Utilization') or '')
        # Flexure may have other unresolved rows: the controlling numeric row
        # is not an assertion that every source row passes.
        if check == 'Shear + Torsion':
            shear = current_frames.get('Shear')
            torsion = current_frames.get('Torsion')
            gate = ap._beam_uls_combined_vt_source_strength_gate(shear, torsion)
            reason = str(gate.get('detail') or '')
            if gate.get('has_blocker'):
                status = 'SOURCE BLOCKED'
            elif gate.get('has_review') or shear is None or torsion is None or shear.empty or torsion.empty:
                status = 'FAIL' if 'FAIL' in status.upper() else 'REVIEW — SOURCE'
    return row, status, reason, utilization


def source_identity(row):
    """Recorded provenance, never synthesize a missing bound or stage."""
    fields = ('Stage', 'Source ItemType', 'Source row set', 'Source occurrence',
              'Source file', 'Source sheet', 'Source Excel row', 'Source SHA256',
              'Source coupling', 'StepType', 'StepNum', 'Direction', 'Section face', 'Fiber')
    out = {}
    for field in fields:
        v = row.get(field)
        if v is not None and str(v).strip().lower() not in {'', '-', 'nan', '<na>', 'none', 'nat'}:
            out[field] = v
    return out


def stored_service_control(summary, rows):
    """Do not rerank SLS points or pair max utilization from another point.

    The source summary may report a maximum ratio distinct from its selected
    acceptance point (e.g. a no-tension failure without a numeric ratio).
    """
    case, point = summary.get('governing_combo'), summary.get('governing_point')
    if case is None or point is None:
        return {}, 'Source governing case/point not recorded.'
    candidates = [r for r in rows.to_dict('records') if r.get('combo_name') == case
                  and r.get('point_name') == point and r.get('include_in_governing', True) is not False]
    if len(candidates) != 1:
        return {'combo_name': case, 'point_name': point}, 'Source governing point is missing or ambiguous; no point ratio adopted.'
    return candidates[0], ''


def scaled_value(value, divisor):
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return value/divisor if math.isfinite(value) else None
