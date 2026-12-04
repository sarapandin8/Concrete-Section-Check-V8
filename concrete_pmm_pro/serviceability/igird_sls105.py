"""Input-bound SLS preview policy for imported I-girder service resultants.

No new loss solver: use the existing applied final Pe and staged stress kernels.
The reconstructed gravity component is a preview, not CSI construction history.
"""
from __future__ import annotations
import math
from concrete_pmm_pro.serviceability.girder_prestress_station import active_girder_strand_rows

STAGED_NOTE = ('Assumed simple-span pre-composite girder self-weight + wet deck; '
               'subtracted once from CSI total Mx. Verify against the CSI DEAD history, '
               'support locations, weight distribution and long-term redistribution before final design.')
TOTAL_NOTE = ('CSI total-resultant elastic preview; pre/post-composite load history not reconstructed. '
              'Not a final staged stress verification.')


def require_final_pe(table, force_table=None):
    """Do not silently replace missing loss-adjusted Pe by zero. Debonded ends may be zero."""
    rows = active_girder_strand_rows(table)
    if not rows:
        raise ValueError('Imported SLS excludes prestress: define active strands and apply Prestress / Losses before calculating.')
    pending = active_girder_strand_rows(force_table) if force_table is not None else []
    by_group = {str(r.get('Group ID')): r for r in pending}
    if force_table is not None and not pending:
        raise ValueError('Prestress / Losses has no active force-state rows. Apply the final forces first.')
    if pending and len(by_group) != len(pending):
        raise ValueError('Duplicate group IDs in Prestress / Losses force states.')
    for row in rows:
        for field in ('No. Strands', 'Pe_eff_final/strand_kN', 'y_mm_from_bottom'):
            try:
                value = float(row[field])
                valid = math.isfinite(value) and (value > 0 if field != 'y_mm_from_bottom' else value >= 0)
            except (TypeError, ValueError, KeyError):
                valid = False
            if field == 'No. Strands' and valid and not value.is_integer():
                valid = False
            if not valid:
                raise ValueError(f'Imported SLS excludes prestress: group {row.get("Group ID", "?")} has invalid {field}. Apply Prestress / Losses first.')

        if pending:
            other = by_group.get(str(row.get('Group ID')), {})
            try:
                applied = all(math.isclose(float(row[k]), float(other[k]), abs_tol=1e-6, rel_tol=0)
                              for k in ('Pe_transfer/strand_kN','Pe_construction/strand_kN','Pe_eff_final/strand_kN'))
                applied = applied and float(row['No. Strands']) == float(other.get('No. strands', other.get('No. Strands')))
            except (KeyError, TypeError, ValueError):
                applied = False
            if not applied:
                raise ValueError(f'Prestress / Losses has unapplied or changed force states for {row.get("Group ID", "?")}. Apply to strand layout first.')


def review_case(source, fallback):
    """Merge only physical Before/After faces into one case curve, not Max/Min or sets."""
    if not source or str(source.get('location_type', '')).casefold() not in {'before', 'after'}:
        return fallback
    fields = [source.get(k) for k in ('source_file','bridge_object','girder','case','case_type','sheet','step')]
    fields += ['step '+str(source['step_number']) if source.get('step_number') else '',
               'control '+str(source['control']) if source.get('control') else '',
               'set '+str(source.get('occurrence', 1)), str(source.get('source_sha256',''))[:12]]
    return ' / '.join(str(v) for v in fields if v)


def allocation(*, total_moment, locked_moment, mode, eligible):
    """Conserve imported total; never add an additional dead load to a total."""
    total, locked = float(total_moment), float(locked_moment)
    if not all(math.isfinite(v) for v in (total, locked)):
        raise ValueError('Non-finite service moments.')
    if mode == 'auto_precomp_preview' and eligible:
        return locked, total-locked, STAGED_NOTE
    return 0., total, TOTAL_NOTE


def compression_limit(role, selected, fc, *, code):
    """Use the existing AASHTO sustained preview cap; never loosen selected limits."""
    if role == 'permanent' and 'AASHTO' in str(code).upper():
        return min(float(selected), .45*float(fc))
    return float(selected)
