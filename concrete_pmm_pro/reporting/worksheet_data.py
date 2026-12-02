"""Worksheet labels and evidence selected from a single stored check row."""
from dataclasses import dataclass
import math
import re


@dataclass(frozen=True)
class Worksheet:
    check: str
    member: str
    case: str
    station: str
    basis: str
    status: str
    inputs: tuple
    checks: tuple
    review: tuple
    section: str
    reinforcement: str


# Input rows have an engineering name, symbol, native source field and unit.
_COMMON_INPUTS = (
    ('Concrete strength', "f′c", "f'c MPa", 'MPa', 2),
    ('Stirrup yield strength', 'fy', 'fy MPa', 'MPa', 0),
    ('Effective shear depth', 'dv', 'dv mm', 'mm', 2),
    ('Effective web width', 'bv', 'bw mm', 'mm', 1),
    ('Stirrup area / spacing', 'Av/s', 'Av/s mm2/mm', 'mm²/mm', 4),
    ('Provided spacing', 's', 'Spacing mm', 'mm', 1),
    ('Resistance factor', 'φ', 'φ', '', 3),
)
_INPUTS = {
    'Flexure': (
        ('Primary-axis moment', 'Mu', 'Demand kN-m', 'kN·m', 2),
        ('Concurrent axial force', 'Nu', 'Nu kN', 'kN', 2),
        ('Resistance factor', 'φ', 'φ value', '', 3),
    ),
    'Shear': (('Factored shear', '|Vu|', 'Abs demand kN', 'kN', 2), *_COMMON_INPUTS),
    'Torsion': (
        ('Factored torsion', '|Tu|', 'Abs demand kN-m', 'kN·m', 2),
        ('Shear flow area', 'Ao', 'Ao mm2', 'mm²', 1),
        ('Hoop perimeter', 'ph', 'ph mm', 'mm', 1),
        *_COMMON_INPUTS,
    ),
    'Shear + Torsion': (
        ('Concurrent shear', 'Vu', 'Source Vuy kN', 'kN', 2),
        ('Concurrent torsion', 'Tu', 'Source Tu kN-m', 'kN·m', 2),
        ('Concurrent moment', 'Mu', 'Source Mux kN-m', 'kN·m', 2),
        ('Concurrent axial force', 'Nu', 'Source Nu kN', 'kN', 2),
        *_COMMON_INPUTS,
    ),
}
_GENERIC_INPUTS = (
    ('Demand', '', 'Demand', '', None), ('Resistance', '', 'Capacity', '', None),
    ('Section or zone', '', 'Section ID', '', None),
    ('Section face', '', 'Section face', '', None),
    ('Evaluation point', '', 'Point', '', None),
    ('Signed stress', 'σ', 'Stress MPa', 'MPa', 3),
    ('Stress limit', '', 'Limit MPa', 'MPa', 3),
    ('Deflection', 'δ', 'Demand mm', 'mm', 3),
    ('Deflection limit', '', 'Limit mm', 'mm', 3),
    ('Deflection', 'δ', 'Demand (mm)', 'mm', 3),
    ('Deflection limit', '', 'Limit (mm)', 'mm', 3),
)


def _number(value):
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def _label(row, *fields):
    for field in fields:
        value = row.get(field)
        if value is not None and str(value).strip() not in {'', '-', '—', 'nan', '<NA>', 'None', 'NaT'}:
            return str(value)
    return ''


def _formatted(row, key, digits):
    value = _number(row.get(key))
    return f'{value:,.{digits}f}' if value is not None else '—'


def _comparison(row, left, right, unit, *, digits=2):
    a, b = _number(row.get(left)), _number(row.get(right))
    if a is None or b is None:
        return '—'
    # Compare the displayed operands to avoid showing a rounded equality
    # with a strict greater-than sign. The original check status stays separate.
    lhs, rhs = f'{a:,.{digits}f}', f'{b:,.{digits}f}'
    sign = '=' if lhs == rhs else '≤' if a < b else '≥'
    return f'{lhs} {sign} {rhs} {unit}'


def _checks(check, row):
    if check == 'Shear':
        detail = _label(row, 'Detailing status')
        rows = tuple(
            (label, _comparison(row, a, b, unit, digits=digits),
             _formatted(row, ratio, 3),
             (detail if detail == 'PASS' else '—') if status == 'Detailing status' else _label(row, status) or '—')
            for label, a, b, unit, ratio, status, digits in (
                ('Shear strength', 'Abs demand kN', 'φVn kN', 'kN', 'Strength D/C value', 'Strength status', 2),
                ('Minimum Av/s', 'Av/s mm2/mm', 'Av/s required mm2/mm', 'mm²/mm', 'Av/s min D/C', 'Detailing status', 4),
                ('Maximum spacing', 'Spacing mm', 's max mm', 'mm', 'Spacing D/C', 'Detailing status', 1),
            ) if _number(row.get(ratio)) is not None
        )
        return rows + ((('Stirrup detailing', '—', '—', detail),) if detail and detail != 'PASS' else ())
    gates = (
        ('Flexural strength', ('Utilization value', 'D/C value'), ('Numerical status',)),
        ('Torsion threshold', (), ('Threshold status',)),
        ('Transverse reinforcement', ('Transverse D/C value',), ('Transverse status',)),
        ('Longitudinal reinforcement', ('Longitudinal D/C value',), ('Longitudinal status',)),
        ('Section stress', ('Stress D/C value',), ('Stress status',)),
    )
    if check != 'Flexure':
        gates = gates[1:]
    checks = []
    for label, ratios, statuses in gates:
        ratio = next((_formatted(row, key, 3) for key in ratios if _number(row.get(key)) is not None), '—')
        status = _label(row, *statuses)
        if status or ratio != '—':
            checks.append((label, '—', ratio, status or '—'))
    return tuple(checks)


def worksheet_record(row, check, member='', *, basis=''):
    inputs = []
    for label, symbol, key, unit, digits in _INPUTS.get(check, _GENERIC_INPUTS):
        value = _label(row, key) if digits is None else _formatted(row, key, digits)
        if value and value != '—':
            inputs.append((label, symbol or '—', value, unit or '—'))
    station = _label(row, 'Station s (m)', 'Station x (m)', 'Governing x', 'x (m)')
    if _number(station) is not None:
        station = f'{float(station):.3f} m'
    status = _label(row, 'Status', 'Overall status', 'status')
    reasons = ()
    if status and status.upper() not in {'PASS', 'PREVIEW PASS'}:
        reason = _label(row, 'End section review', 'Reason', 'Review reason', 'Reference review')
        notes = _label(row, 'Notes')
        selected = [s.strip() for s in re.split(r';\s+|(?<=\.)\s+(?=[A-Z])', notes)
                    if re.search(r'not confirmed|requires a current PASS|\bpending\b|\bblocked\b', s, re.I)]
        reasons = tuple(dict.fromkeys(filter(None, [reason, *selected[:2]])))
    return Worksheet(check, member, _label(row, 'Case', 'Case Name', 'combo_name'), station,
                     _label(row, 'Code basis', 'Limit basis', 'Basis') or basis,
                     status, tuple(inputs), _checks(check, row), reasons,
                     ' | '.join(filter(None, (_label(row, 'Section basis', 'Section ID'), _label(row, 'Zone')))),
                     _label(row, 'Stirrup'))
