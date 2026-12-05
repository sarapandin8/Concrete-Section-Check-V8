"""Explicit, positional deletion of provided transverse reinforcement rows.

Selection is UI-only. Physical table columns, persistent schema and engineering
checks are unchanged. Torsion confirmations are keyed by zone name, so remove
a deleted name (also when duplicated) rather than transfer its qualification.
"""
from __future__ import annotations

import pandas as pd

TABLE = "beam_girder_shear_reinforcement_table"
TORSION = "beam_girder_torsion_zone_settings"
REVISION = "beam_girder_shear_reinforcement_editor_revision"
VALID = "beam_girder_shear_reinforcement_valid"
TORSION_EDITOR = "beam_girder_torsion_zone_definition_editor"


def _zone(value):
    if value is None or pd.isna(value):
        return "Zone"
    return str(value).strip() or "Zone"


def row_label(table, position):
    row = table.iloc[position]
    name = row.get("Zone")
    name = "(blank zone)" if name is None or pd.isna(name) or not str(name).strip() else str(name).strip()
    def coordinate(value):
        try:
            return f"{float(value):g}" if pd.notna(value) else "—"
        except (TypeError, ValueError):
            return "—"
    return f"Row {position + 1} · {name} · {coordinate(row.get('x_start_m'))}–{coordinate(row.get('x_end_m'))} m"


def split_delete(table, positions):
    """Return exact surviving rows and removed names, without modifying input."""
    base = table.reset_index(drop=True)
    indices = set()
    for position in positions:
        # Accept Streamlit's numeric-string row keys, but not bool or fractions.
        if isinstance(position, bool):
            continue
        if isinstance(position, str) and position.isdecimal():
            position = int(position)
        if isinstance(position, int) and 0 <= position < len(base):
            indices.add(position)
    if not indices:
        return base.copy(deep=True), set()
    removed = {_zone(base.iloc[i].get("Zone")) for i in indices}
    return base.drop(index=sorted(indices)).reset_index(drop=True), removed


def publish_deletion(state, remaining, removed_names):
    """Store both live and project records; rotate editors and clear readiness."""
    if not removed_names:
        return False
    remaining = remaining.reset_index(drop=True).copy(deep=True)
    metadata = dict(state.get("project_metadata") or {})
    raw = state.get(TORSION)
    if not isinstance(raw, list):
        raw = metadata.get(TORSION, [])
    current_names = {_zone(name) for name in remaining.get("Zone", [])}
    records = [
        dict(row) for row in raw if isinstance(row, dict)
        and _zone(row.get("Zone")) in current_names
        and _zone(row.get("Zone")) not in removed_names
    ] if isinstance(raw, list) else []
    state[TABLE] = remaining
    state[TORSION] = records
    metadata[TABLE] = remaining.to_dict("records")
    metadata[TORSION] = records
    state["project_metadata"] = metadata
    state[VALID] = False
    state[REVISION] = int(state.get(REVISION, 0) or 0) + 1
    state.pop(TORSION_EDITOR, None)
    return True
