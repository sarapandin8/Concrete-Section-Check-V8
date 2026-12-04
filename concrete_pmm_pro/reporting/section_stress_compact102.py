"""Lossless presentation views for generic section service-stress reports.

No stress, limit, utilization or acceptance is recalculated. Original report
rows and calculations remain available in the detailed report and evidence ZIP.
"""
from collections import defaultdict

TITLE = 'Section service stress results'
MAIN = ('Case', 'Point', 'Stress (MPa)', 'Limit (MPa)', 'Utilization', 'Status')
FORMULAS = {
    'σtotal = σexternal + σprestress',
    'σtotal = σexternal + σprestress; utilization = |σtotal| / applicable stress limit',
}


def stress_views(data):
    """Return a complete decision panel and its lossless supporting panel.

    The ordinal is a report-local key, independent of case/point duplication.
    Do not reinterpret alternative stress fields or partially known schemas.
    """
    if (data.empty or not data.columns.is_unique or 'Report row' in data
            or not set(MAIN).issubset(data.columns)):
        return None
    indexed = data.assign(**{'Report row': range(1, len(data)+1)})
    extras = [c for c in data.columns if c not in MAIN]
    if not extras:
        return None
    main = indexed[['Report row', *MAIN]].copy()
    detail = indexed[['Report row', *extras]].copy()
    main.attrs['report_keep_all'] = True
    detail.attrs['report_keep_all'] = True
    detail.attrs['report_repeat_columns'] = ['Report row']
    return main, detail


def stress_method_groups(calculations, worksheets):
    """Group only the known generic stress formula and identical references.

    Every substitution and result is kept, including duplicate contexts. Any
    unexpected calculation/worksheet falls back to the existing full renderer.
    """
    if worksheets or not calculations or any(c.formula not in FORMULAS for c in calculations):
        return None
    groups = defaultdict(list)
    for index, calc in enumerate(calculations, 1):
        groups[(calc.formula, calc.reference)].append((index, calc.title, calc.substitution, calc.result))
    return list(groups.items())
