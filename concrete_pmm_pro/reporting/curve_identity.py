"""Conservative report-only curve routing; never infer source occurrence order."""
from __future__ import annotations
import numpy as np
import pandas as pd

# These are identity fields, not independent force-component maxima. Retain
# every recorded distinction, including native CSI bounds when supplied.
_FIELDS = ('case', 'case name', 'combo_name', 'outputcase', 'stage', 'girder',
           'member', 'section face', 'fiber', 'point_name', 'steptype', 'step type',
           'itemtype', 'item type', 'stepnum', 'step number', 'step', 'occurrence',
           'source file', 'source sheet', 'source member', 'source outputcase',
           'source steptype', 'source itemtype', 'source stepnum', 'source occurrence',
           'source case type', 'source casetype', 'source lctype', 'source sha256',
           'row set', 'source row set', 'source step number', 'source coupling',
           'bound', 'source bound')


def finite_numeric(series):
    values = pd.to_numeric(series, errors='coerce')
    return values.where(np.isfinite(values))


def curve_groups(data, *, exclude=()):
    fields = [c for c in data if str(c).strip().casefold() in _FIELDS and str(c).strip().casefold() not in exclude]
    if not fields:
        return [('', data)]
    groups = []
    for key, rows in data.groupby(fields, dropna=False, sort=False, observed=True):
        parts = key if isinstance(key, tuple) else (key,)
        # Explicit field labels disambiguate stage, case and bound in a key.
        label = ('Not recorded' if pd.isna(parts[0]) else str(parts[0])) if len(fields)==1 else ' / '.join(
            f'{field}={"Not recorded" if pd.isna(value) else value}' for field, value in zip(fields, parts))
        groups.append((label, rows))
    return groups


def station_mode(rows, xkey, *, force_markers=False):
    """If repeated or missing x prevents a unique path, plot points only.

    Retain every y value and every source row, even at the same coordinate.
    Missing x values are unplottable, not invented. No path is guessed.
    """
    x = rows[xkey]
    ambiguous = bool(x.dropna().duplicated().any())
    missing = int(x.isna().sum())
    mode = 'markers' if force_markers or ambiguous or missing else 'lines+markers'
    return mode, ambiguous, missing
