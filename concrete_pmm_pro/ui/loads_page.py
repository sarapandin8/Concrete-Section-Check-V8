"""Loads tab UI and conversion helpers.

The Loads tab is intentionally paste-friendly: engineers commonly copy factored
load combinations from Excel, CSiBridge, ETABS, or post-processing spreadsheets.
Parsing helpers therefore accept both the current column names and legacy aliases.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from io import BytesIO
import re
from typing import Any

import pandas as pd
import streamlit as st
from .batch_editor152 import batch_data_editor

from concrete_pmm_pro.core.analysis import AnalysisModeSettings
from concrete_pmm_pro.core.analysis_modes import analysis_mode_label
from concrete_pmm_pro.core.models import LoadCase, SectionGeometry
from concrete_pmm_pro.core.units import kN_to_N, kNm_to_Nmm, tonf_to_N, tonfm_to_Nmm
from concrete_pmm_pro.ui.commercial import render_metric_cards, render_page_header, render_section_bar
from concrete_pmm_pro.crossbeam.station_force_contract import (
    CANONICAL_FORCE_UNIT as CROSSBEAM_CANONICAL_FORCE_UNIT,
    CANONICAL_MOMENT_UNIT as CROSSBEAM_CANONICAL_MOMENT_UNIT,
    CB_EFFECTIVE_PRESTRESS_LOADS_LINK_KEY,
    CB_STATION_FORCE_CONTRACT_KEY,
    CB_STATION_FORCE_VALIDATION_KEY,
    CROSSBEAM_SLS_STAGE_OPTIONS as VERIFIED_CROSSBEAM_SLS_STAGE_OPTIONS,
    CROSSBEAM_SLS_STATION_FORCE_COLUMNS,
    CROSSBEAM_ULS_STATION_FORCE_COLUMNS,
    build_station_force_analysis_handoff,
    canonical_effective_prestress_link,
    canonical_station_force_contract,
    canonical_storage_contract,
    canonical_sls_stage,
    default_station_force_contract,
    normalize_station_force_rows,
    validate_station_force_rows,
)
from concrete_pmm_pro.analysis.girder_construction_uls import (
    BEAM_GIRDER_CONSTRUCTION_ULS_SETTINGS_KEY,
    build_construction_uls_demand,
    construction_uls_settings_from_mapping,
)
from concrete_pmm_pro.serviceability.girder_sls_load_components import (
    BEAM_GIRDER_SYSTEM_SETTINGS_KEY,
    BEAM_GIRDER_SLS_AUTO_LOAD_SETTINGS_KEY,
    BUILDING_BEAM_GIRDER_SERVICE_LOAD_SETTINGS_KEY,
    DEFAULT_BARRIER_SIDEWALK_TOTAL_AREA_BOTH_SIDES_M2,
    DEFAULT_CONCRETE_UNIT_WEIGHT_KN_M3,
    DEFAULT_WEARING_THICKNESS_MM,
    auto_load_breakdown_for_stage,
    auto_load_settings_from_mapping,
    barrier_sidewalk_load_per_girder_kN_m,
    building_service_load_components_kN_m,
    building_service_load_settings_from_mapping,
    building_service_moment_rows,
    building_service_total_load_kN_m,
    system_settings_from_mapping,
    wearing_surface_load_per_girder_kN_m,
    other_sdl_load_per_girder_kN_m,
)

LOAD_TYPE_OPTIONS = ["ULS", "SLS", "Extreme", "Construction", "Other"]
FORCE_UNIT_OPTIONS = ["kN", "N", "tonf"]
MOMENT_UNIT_OPTIONS = ["kN-m", "N-mm", "tonf-m"]
EDITOR_COLUMNS = ["Active", "Case Name", "Limit State", "Pu", "Mux", "Muy", "Note"]

# LOADS.WORKFLOW1B — workflow-specific table schemas.
# These tables intentionally remain separate from the existing LoadCase PMM
# solver contract.  Column/Pier tables are mapped back to Pu/Mux/Muy for the
# existing PMM workflow; Beam/Girder tables are stored as future-ready data only.
COLUMN_ULS_LOAD_COLUMNS = ["Active", "Case Name", "Pu", "Mux", "Muy", "Vux", "Vuy", "Tu", "Note"]
COLUMN_SLS_LOAD_COLUMNS = ["Active", "Case Name", "P", "Mx", "My", "Note"]
BEAM_ULS_LOAD_COLUMNS = ["Active", "Station x (m)", "Case Name", "Mux", "Vuy", "Tu", "Muy", "Vux", "Nu", "Note"]

# LOADS.TEMPLATE1 — ULS Beam/Girder import modes keep default input minimal while
# making the engineering assumption explicit and auditable.  Users may still
# add rows/cases manually in the dynamic table or import larger templates.
BEAM_ULS_INPUT_MODE_MINIMUM = "Minimum design input — primary gravity combo"
BEAM_ULS_INPUT_MODE_ENVELOPE = "Governing envelope input"
BEAM_ULS_INPUT_MODE_FULL = "Full combination input"
BEAM_ULS_INPUT_MODE_REVIEW = "Governing-only / engineering review"
BEAM_ULS_INPUT_MODE_OPTIONS = [
    BEAM_ULS_INPUT_MODE_MINIMUM,
    BEAM_ULS_INPUT_MODE_ENVELOPE,
    BEAM_ULS_INPUT_MODE_FULL,
    BEAM_ULS_INPUT_MODE_REVIEW,
]
BEAM_ULS_INPUT_MODE_STATE_KEY = "beam_uls_input_mode"

BEAM_SLS_LOAD_COLUMNS = ["Active", "Station x (m)", "Case Name", "Stage", "Load Component", "Section Basis", "N", "Mx", "My", "Vy", "Vx", "T", "Note"]

# CROSSBEAM.LOADS1B — preserve the established member-workflow pattern: the
# engineer selects row-coupled design forces at each station. Raw frame-element
# I/J-end output is not required by this section-checking application.
CROSSBEAM_ULS_LOAD_TABLE_KEY = "crossbeam_uls_loads_table"
CROSSBEAM_SLS_LOAD_TABLE_KEY = "crossbeam_sls_loads_table"
CROSSBEAM_ULS_EDITOR_KEY = "crossbeam_uls_loads_editor"
CROSSBEAM_SLS_EDITOR_KEY = "crossbeam_sls_loads_editor"
CROSSBEAM_ULS_LOAD_COLUMNS = list(CROSSBEAM_ULS_STATION_FORCE_COLUMNS)
CROSSBEAM_SLS_LOAD_COLUMNS = list(CROSSBEAM_SLS_STATION_FORCE_COLUMNS)
CROSSBEAM_SLS_STAGE_EDITOR_COLUMNS = [column for column in CROSSBEAM_SLS_LOAD_COLUMNS if column != "Stage"]
CROSSBEAM_SLS_STAGE_OPTIONS = list(VERIFIED_CROSSBEAM_SLS_STAGE_OPTIONS)
# LOADS.SLS2A keeps Load Component as internal/project metadata for backward
# compatibility, but the commercial Beam/Girder SLS editor exposes only the
# check stage.  The component meaning is derived from the selected stage.
BEAM_SLS_EDITOR_COLUMNS = ["Active", "Station x (m)", "Case Name", "Stage", "Section Basis", "N", "Mx", "My", "Vy", "Vx", "T", "Note"]
# LOADS.SLS2C presents the SLS inputs as stage sub-tabs while keeping one
# backend/project table.  Each tab edits only its own stage rows.
BEAM_SLS_STAGE_EDITOR_COLUMNS = ["Active", "Station x (m)", "Case Name", "Section Basis", "N", "Mx", "My", "Vy", "Vx", "T", "Note"]
BEAM_STAGE_OPTIONS = [
    "",
    "Transfer stage",
    "Construction stage",
    "Service stage",
    "User-defined",
]
BEAM_LOAD_COMPONENT_OPTIONS = [
    "",
    "Girder self-weight",
    "Girder self-weight + wet deck/topping",
    "Total SLS resultant",
    "User-defined",
]

_LOAD_COMPACT_CARD_CSS = """
<style>
.cpmm-load-compact-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
  gap: 0.50rem;
  margin: 0.48rem 0 0.38rem 0;
}
.cpmm-load-compact-grid.columns-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.cpmm-load-compact-grid.columns-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.cpmm-load-compact-grid.columns-5 { grid-template-columns: repeat(5, minmax(0, 1fr)); }
.cpmm-load-compact-card {
  border: 1px solid #cfe0ff;
  border-left: 4px solid #1d6fe7;
  border-radius: 11px;
  background: linear-gradient(180deg, #ffffff 0%, #f6faff 100%);
  padding: 0.54rem 0.62rem;
  min-height: 66px;
  box-shadow: 0 3px 10px rgba(7, 26, 51, 0.040);
}
.cpmm-load-compact-card.ready {
  border-left-color: #22a447;
  background: linear-gradient(180deg, #ffffff 0%, #f5fff7 100%);
}
.cpmm-load-compact-card.warning {
  border-left-color: #f59e0b;
  background: linear-gradient(180deg, #ffffff 0%, #fffaf0 100%);
}
.cpmm-load-compact-card.neutral {
  border-left-color: #98a2b3;
  background: linear-gradient(180deg, #ffffff 0%, #fbfcfd 100%);
}
.cpmm-load-compact-label {
  color: #526f8d;
  font-size: 0.60rem;
  font-weight: 950;
  letter-spacing: 0.065em;
  text-transform: uppercase;
  margin-bottom: 0.15rem;
}
.cpmm-load-compact-value {
  color: #0b3a66;
  font-size: 0.95rem;
  font-weight: 900;
  line-height: 1.12;
  overflow-wrap: anywhere;
}
.cpmm-load-compact-detail {
  color: #667085;
  font-size: 0.66rem;
  line-height: 1.24;
  margin-top: 0.12rem;
}
@media (max-width: 900px) {
  .cpmm-load-compact-grid.columns-3,
  .cpmm-load-compact-grid.columns-4,
  .cpmm-load-compact-grid.columns-5 {
    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  }
}
</style>
"""


def _render_load_compact_cards(cards: list[dict[str, object]], *, columns: int = 4) -> None:
    """Render compact load-workspace summary cards without changing load data."""

    safe_columns = max(1, min(int(columns or 4), 5))
    card_html: list[str] = []
    for card in cards:
        status = str(card.get("status", "info") or "info")
        title = escape(str(card.get("title", "")))
        value = escape(str(card.get("value", "")))
        detail = escape(str(card.get("detail", "")))
        card_html.append(
            f'<div class="cpmm-load-compact-card {status}">'
            f'<div class="cpmm-load-compact-label">{title}</div>'
            f'<div class="cpmm-load-compact-value">{value}</div>'
            f'<div class="cpmm-load-compact-detail">{detail}</div>'
            '</div>'
        )
    st.markdown(
        _LOAD_COMPACT_CARD_CSS
        + f'<div class="cpmm-load-compact-grid columns-{safe_columns}">'
        + "".join(card_html)
        + "</div>",
        unsafe_allow_html=True,
    )

BEAM_SECTION_BASIS_OPTIONS = ["", "Precast gross", "Composite transformed", "User-defined"]
PRECAST_COMPOSITE_GIRDER_PRESET_KEYS = {
    "parametric_i_girder",
    "u_girder",
    "box_section_fillet",
    "precast_box_beam_exterior",
    "parametric_plank_girder_interior",
    "parametric_plank_girder_exterior",
}
# Historical source-test phrase: Import LL+IM only from CSiBridge. Native totals now have a separate load-content contract.
WORKFLOW_LOAD_TABLE_KEYS = (
    "igird_uls_member_bank",
    "igird_uls_member_selection",
    "igird_sls_member_bank",
    "igird_sls_member_selection",
    "column_uls_loads_table",
    "column_sls_loads_table",
    "beam_uls_loads_table",
    "beam_sls_loads_table",
    CROSSBEAM_ULS_LOAD_TABLE_KEY,
    CROSSBEAM_SLS_LOAD_TABLE_KEY,
)
IMPORT_FILE_TYPES = ["xlsx", "csv"]
LEGACY_COLUMN_RENAMES = {
    "Combo Name": "Case Name",
    "Load Type": "Limit State",
    "Description": "Note",
    "Remarks": "Note",
    "P": "Pu",
    "Axial": "Pu",
    "Mx": "Mux",
    "My": "Muy",
}
LOAD_TYPE_ALIASES = {
    "u": "ULS",
    "uls": "ULS",
    "strength": "ULS",
    "s": "SLS",
    "sls": "SLS",
    "service": "SLS",
    "extreme": "Extreme",
    "ext": "Extreme",
    "construction": "Construction",
    "const": "Construction",
    "other": "Other",
}


@dataclass(frozen=True)
class LoadParseResult:
    load_cases: list[LoadCase]
    errors: list[str]
    warnings: list[str]
    info: list[str]


@dataclass(frozen=True)
class LoadCaseSummary:
    total_rows: int
    valid_rows: int
    active_rows: int
    active_uls_rows: int
    active_sls_rows: int
    inactive_rows: int
    excluded_rows: int



def _analysis_mode_from_session_state() -> AnalysisModeSettings:
    value = st.session_state.get("analysis_mode_settings")
    if isinstance(value, AnalysisModeSettings):
        return value
    if isinstance(value, dict):
        return AnalysisModeSettings.model_validate(value)
    return AnalysisModeSettings()


def _render_load_workflow_notice() -> None:
    settings = _analysis_mode_from_session_state()
    if settings.member_type == "portal_frame_crossbeam":
        st.info(
            f"Active member workflow: {analysis_mode_label(settings)}. "
            "This main Loads workspace owns Crossbeam ULS and SLS design-demand imports only, consistent with the Bridge Beam/Girder workflow. "
            "The engineer imports selected row-coupled forces at each design station."
        )
        st.caption(
            "Construction-stage FEA response used only by Time-Dependent prestress loss is intentionally separated and managed in Sections → Prestress Loss → Time-Dependent."
        )
        return
    st.info(
        f"Active member workflow: {analysis_mode_label(settings)}. "
        "Loads are entered in workflow-specific ULS and SLS tables. "
        "Column/Pier PMM mode maps ULS/SLS force resultants to the existing Pu/Mux/Muy PMM table analysis contract."
    )
    if settings.member_type == "beam_girder":
        st.caption(
            "Bridge Beam/Girder SLS rows can be selected in Analysis for quick preview checks. "
            "ULS rows and full staged summation are stored for future final design checks. "
            "Native CSI total SLS imports use the complete external resultant without adding automatic DL/SDL again. "
            "Legacy incremental inputs can contain LL+IM with app-generated dead loads."
        )
    elif settings.member_type == "building_beam_girder":
        st.info(
            "Building Beam/Girder ACI workflow uses building-style service loads. Transfer and Construction SLS basis is auto-calculated where possible; "
            "Service inputs use SDL/LL area loads with tributary width. Bridge-specific barrier/sidewalk/wearing surface and CSiBridge workflows are hidden."
        )


def _axis_convention_rows() -> list[tuple[str, str]]:
    """Shared section/load action convention for engineering UI text."""

    return [
        ("x-axis", "Horizontal section width direction in the section preview"),
        ("y-axis", "Vertical section depth direction; positive upward in the section preview"),
        ("z-axis", "Member / girder longitudinal axis"),
        ("Mux", "Moment about x-axis; main vertical bending for typical girders"),
        ("Muy", "Moment about y-axis; lateral/minor bending for typical girders"),
        ("Vux", "Shear force in x-direction; lateral shear"),
        ("Vuy", "Shear force in y-direction; vertical shear"),
        ("Tu", "Torsion about the member longitudinal axis"),
    ]


def _render_axis_convention_panel() -> None:
    settings = _analysis_mode_from_session_state()
    st.markdown("**Axis Convention for Load Tables**")
    if settings.member_type == "portal_frame_crossbeam":
        st.caption(
            "Portal Frame Crossbeam uses the external FEA member-action convention below. Confirm the FEA local axes and signs before Apply."
        )
        rows = [
            ("s", "Physical Crossbeam station from left end, s = 0 to L"),
            ("P", "Axial force; compression positive"),
            ("V2", "Vertical shear in the Crossbeam s–vertical analysis plane"),
            ("T", "Torsion about the Crossbeam longitudinal s-axis"),
            ("M3", "Bending moment in the Crossbeam s–vertical plane; sagging positive"),
        ]
    else:
        st.caption(
            "LOADS.WORKFLOW1 uses explicit x/y/z-axis action names instead of major/minor labels so users do not "
            "have to reinterpret the design axes. Confirm these axes against the section preview before entering loads."
        )
        rows = _axis_convention_rows()
    st.dataframe(pd.DataFrame(rows, columns=["Item", "Meaning"]), use_container_width=True, hide_index=True)


def _stringify_table(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Normalize a keyed data-editor table without assuming every table uses ``Active``.

    The shared load editors use an ``Active`` checkbox, while the Crossbeam
    time-dependent permanent-event schedule intentionally uses ``Adopt``.
    PTLOSS4B3B originally reused this helper but it unconditionally indexed
    ``normalized["Active"]``, causing the deployed schedule editor to raise a
    ``KeyError`` before the import controls rendered.  Boolean columns are now
    inferred from the requested schema and retain safe per-column defaults.
    """

    normalized = df.copy()
    boolean_defaults = {
        "Active": True,
        "Adopt": False,
    }
    boolean_columns = [column for column in columns if column in boolean_defaults]

    for column in columns:
        if column not in normalized.columns:
            normalized[column] = boolean_defaults.get(column, "")
    normalized = normalized[columns].copy()

    for column in boolean_columns:
        default = boolean_defaults[column]
        normalized[column] = normalized[column].map(
            lambda value, *, _default=default: _to_bool(value, default=_default)
        ).astype(bool)

    for column in columns:
        if column in boolean_columns:
            continue
        normalized[column] = normalized[column].map(lambda value: "" if _is_blank(value) else str(value))
    return normalized



def _dataframes_equal_for_editor(left: pd.DataFrame, right: pd.DataFrame, columns: list[str]) -> bool:
    """Return True when two editor tables are identical after normalization.

    Streamlit's data_editor keeps an internal widget state.  For SelectboxColumn
    cells, persisting the edited dataframe and immediately rerunning avoids the
    confusing behaviour where a dropdown change appears to require a second
    selection before the backing workflow table reflects the new value.
    """

    left_norm = _stringify_table(pd.DataFrame(left), columns).reset_index(drop=True)
    right_norm = _stringify_table(pd.DataFrame(right), columns).reset_index(drop=True)
    return left_norm.equals(right_norm)


def _data_editor_payload_to_dataframe(payload: Any, fallback_table: pd.DataFrame | None = None) -> pd.DataFrame:
    """Return a full dataframe from a Streamlit data_editor value or patch payload.

    Streamlit stores keyed ``st.data_editor`` changes as patch dictionaries during
    callbacks, for example ``edited_rows`` / ``added_rows`` / ``deleted_rows``.
    The returned value from ``st.data_editor`` is normally a dataframe, but the
    callback path is the only reliable way to persist the *first* edit before the
    next rerun.  This helper reconstructs the full table from the previous
    source-of-truth table plus the patch payload.
    """

    if isinstance(payload, pd.DataFrame):
        return payload.reset_index(drop=True).copy()
    if payload is None:
        return pd.DataFrame(fallback_table).reset_index(drop=True).copy() if fallback_table is not None else pd.DataFrame()
    if isinstance(payload, list):
        return pd.DataFrame(payload).reset_index(drop=True)
    if not isinstance(payload, dict):
        return pd.DataFrame(payload).reset_index(drop=True)

    if {"edited_rows", "added_rows", "deleted_rows"}.intersection(payload.keys()):
        df = pd.DataFrame(fallback_table).reset_index(drop=True).copy() if fallback_table is not None else pd.DataFrame()
        edited_rows = payload.get("edited_rows") or {}
        for raw_index, changes in edited_rows.items():
            try:
                row_index = int(raw_index)
            except (TypeError, ValueError):
                continue
            if row_index < 0:
                continue
            while row_index >= len(df.index):
                df.loc[len(df.index)] = {column: "" for column in df.columns}
            if isinstance(changes, dict):
                for column, value in changes.items():
                    if column not in df.columns:
                        df[column] = ""
                    df.at[row_index, column] = value

        deleted_rows = payload.get("deleted_rows") or []
        delete_indices: list[int] = []
        for raw_index in deleted_rows:
            try:
                delete_indices.append(int(raw_index))
            except (TypeError, ValueError):
                continue
        if delete_indices and not df.empty:
            df = df.drop(index=[index for index in set(delete_indices) if index in df.index]).reset_index(drop=True)

        added_rows = payload.get("added_rows") or []
        if added_rows:
            df = pd.concat([df, pd.DataFrame(added_rows)], ignore_index=True)
        return df.reset_index(drop=True)

    try:
        return pd.DataFrame(payload).reset_index(drop=True)
    except ValueError:
        return pd.DataFrame([payload]).reset_index(drop=True)


def _sync_simple_load_editor_to_table(state_key: str, editor_key: str, columns: list[str]) -> None:
    """Commit the first keyed data-editor edit into the load-table source of truth."""

    fallback = _stringify_table(pd.DataFrame(st.session_state.get(state_key)), columns)
    payload = st.session_state.get(editor_key)
    normalized = _stringify_table(_data_editor_payload_to_dataframe(payload, fallback), columns)
    st.session_state[state_key] = normalized
    _sync_workflow_load_tables_metadata()


def _sync_beam_sls_stage_editor_to_table(editor_key: str, stage_label: str) -> None:
    """Commit first-edit changes from one SLS stage editor into the backend table."""

    current_table = _normalize_beam_sls_load_table(pd.DataFrame(st.session_state.get("beam_sls_loads_table")))
    fallback = _beam_sls_stage_editor_rows(current_table, stage_label)
    payload = st.session_state.get(editor_key)
    edited_stage = _stringify_table(_data_editor_payload_to_dataframe(payload, fallback), BEAM_SLS_STAGE_EDITOR_COLUMNS)
    st.session_state["beam_sls_loads_table"] = _beam_sls_table_after_stage_edit(current_table, stage_label, edited_stage)
    from concrete_pmm_pro.io.girder_sls_import import invalidate_views
    invalidate_views(st.session_state)
    _sync_workflow_load_tables_metadata()


def _crossbeam_sls_stage_default_row(stage_label: str) -> dict[str, object]:
    stage = canonical_sls_stage(stage_label)
    if stage == "Transfer stage":
        case_name = "SLS-TR-01"
        note = "Selected transfer-stage response using immediate-loss prestress and the verified transfer support/contact state."
    else:
        case_name = "SLS-SERV-01"
        note = "Selected final-service response after final prestress loss; primary and secondary prestress are included once in FEA."
    return {
        "Active": False,
        "Station s (m)": 0.0,
        "Check Point": "",
        "Case Name": case_name,
        "Stage": stage,
        "P": 0.0,
        "V2": 0.0,
        "T": 0.0,
        "M3": 0.0,
        "Note": note,
    }


def _normalize_crossbeam_sls_load_table(table: pd.DataFrame) -> pd.DataFrame:
    normalized = _stringify_table(pd.DataFrame(table), CROSSBEAM_SLS_LOAD_COLUMNS)
    if normalized.empty:
        return pd.DataFrame(columns=CROSSBEAM_SLS_LOAD_COLUMNS)
    normalized["Stage"] = normalized["Stage"].map(canonical_sls_stage)
    return _stringify_table(normalized, CROSSBEAM_SLS_LOAD_COLUMNS)


def _crossbeam_sls_stage_editor_rows(table: pd.DataFrame, stage_label: str) -> pd.DataFrame:
    stage = canonical_sls_stage(stage_label)
    normalized = _normalize_crossbeam_sls_load_table(table)
    stage_rows = normalized[normalized["Stage"].map(canonical_sls_stage) == stage].copy()
    if stage_rows.empty:
        stage_rows = pd.DataFrame([_crossbeam_sls_stage_default_row(stage)], columns=CROSSBEAM_SLS_LOAD_COLUMNS)
    return _stringify_table(stage_rows, CROSSBEAM_SLS_STAGE_EDITOR_COLUMNS).reset_index(drop=True)


def _crossbeam_sls_table_after_stage_edit(
    table: pd.DataFrame, stage_label: str, edited_stage_rows: pd.DataFrame
) -> pd.DataFrame:
    """Merge one fixed-stage editor back into the existing single SLS backend table."""
    stage = canonical_sls_stage(stage_label)
    normalized = _normalize_crossbeam_sls_load_table(table)
    keep_rows = normalized[normalized["Stage"].map(canonical_sls_stage) != stage].copy()
    edited = _stringify_table(pd.DataFrame(edited_stage_rows), CROSSBEAM_SLS_STAGE_EDITOR_COLUMNS)
    new_rows: list[dict[str, object]] = []
    for _, raw_row in edited.iterrows():
        has_case = not _is_blank(raw_row.get("Case Name"))
        has_force = any(not _is_blank(raw_row.get(column)) for column in ("P", "V2", "T", "M3"))
        has_note = not _is_blank(raw_row.get("Note"))
        if not has_case and not has_force and not has_note:
            continue
        row = {column: raw_row.get(column, "") for column in CROSSBEAM_SLS_STAGE_EDITOR_COLUMNS}
        row["Stage"] = stage
        new_rows.append({column: row.get(column, "") for column in CROSSBEAM_SLS_LOAD_COLUMNS})
    if not new_rows:
        new_rows.append(_crossbeam_sls_stage_default_row(stage))
    merged = pd.concat([keep_rows, pd.DataFrame(new_rows, columns=CROSSBEAM_SLS_LOAD_COLUMNS)], ignore_index=True)
    order = {"Transfer stage": 0, "Final service stage": 1}
    merged["__stage_order"] = merged["Stage"].map(lambda value: order.get(canonical_sls_stage(value), 99))
    merged["__station_order"] = merged["Station s (m)"].map(_station_sort_value)
    merged = merged.sort_values(["__stage_order", "__station_order", "Case Name"], kind="stable").drop(columns=["__stage_order", "__station_order"])
    return _normalize_crossbeam_sls_load_table(merged)


def _sync_crossbeam_sls_stage_editor_to_table(editor_key: str, stage_label: str) -> None:
    current_table = _normalize_crossbeam_sls_load_table(pd.DataFrame(st.session_state.get(CROSSBEAM_SLS_LOAD_TABLE_KEY)))
    fallback = _crossbeam_sls_stage_editor_rows(current_table, stage_label)
    payload = st.session_state.get(editor_key)
    edited_stage = _stringify_table(_data_editor_payload_to_dataframe(payload, fallback), CROSSBEAM_SLS_STAGE_EDITOR_COLUMNS)
    st.session_state[CROSSBEAM_SLS_LOAD_TABLE_KEY] = _crossbeam_sls_table_after_stage_edit(current_table, stage_label, edited_stage)
    _sync_workflow_load_tables_metadata()



def _store_editor_table_and_rerun_on_change(
    state_key: str,
    edited_table: pd.DataFrame,
    previous_table: pd.DataFrame,
    columns: list[str],
) -> None:
    """Persist edited load-table data without forcing a second user edit.

    UI.DATAEDITOR.COMMIT1 moves first-edit persistence into ``on_change``
    callbacks.  This post-render path remains as a safety net for the dataframe
    returned by the widget, but it no longer forces ``st.rerun()`` because the
    widget callback already triggers the rerun and has committed the edit before
    the next render.
    """

    normalized = _stringify_table(pd.DataFrame(edited_table), columns)
    st.session_state[state_key] = normalized
    if not _dataframes_equal_for_editor(previous_table, normalized, columns):
        _sync_workflow_load_tables_metadata()

def _beam_sls_stage_label(value: object) -> str:
    """Normalize Beam/Girder SLS rows to the simplified three-stage model."""

    text = "" if _is_blank(value) else str(value).strip()
    cf = text.casefold()
    if not cf:
        return ""
    if "transfer" in cf or "release" in cf:
        return "Transfer stage"
    if "construction" in cf or "deck" in cf or "pre-composite" in cf or "pre composite" in cf or "wet" in cf:
        return "Construction stage"
    if "service" in cf or "final" in cf or "post-composite" in cf or "post composite" in cf or "composite service" in cf:
        return "Service stage"
    if "user" in cf:
        return "User-defined"
    return text


def _beam_sls_component_for_stage(stage: object, existing_component: object = "") -> str:
    """Return the internal component meaning derived from a three-stage SLS row."""

    label = _beam_sls_stage_label(stage)
    if label == "Transfer stage":
        return "Girder self-weight"
    if label == "Construction stage":
        return "Girder self-weight + wet deck/topping"
    if label == "Service stage":
        return "Total SLS resultant"
    if label == "User-defined" and not _is_blank(existing_component):
        return str(existing_component).strip()
    return "" if _is_blank(existing_component) else str(existing_component).strip()


def _active_girder_section_family() -> str:
    """Return the selected Beam/Girder section family without importing Section Builder."""

    family = str(st.session_state.get("girder_section_family") or "").strip()
    if family in {"precast_composite_girder", "general_non_composite_girder"}:
        return family
    preset_key = str(st.session_state.get("section_preset_key") or "").strip()
    if preset_key in PRECAST_COMPOSITE_GIRDER_PRESET_KEYS:
        return "precast_composite_girder"
    category = str(st.session_state.get("section_category") or "").casefold()
    if "precast" in category and "composite" in category and "girder" in category:
        return "precast_composite_girder"
    if "girder" in category:
        return "general_non_composite_girder"
    # The default Beam/Girder preset is a Precast Composite Girder.  Until a
    # section is selected, keep the existing composite-girder default.
    return "precast_composite_girder"


def _active_girder_service_basis_default() -> str:
    """Return the Service-stage section-basis default implied by the section family."""

    stored = str(st.session_state.get("girder_service_default_basis") or "").strip()
    if stored in {"Composite transformed", "Precast gross"}:
        return stored
    if _active_girder_section_family() == "precast_composite_girder":
        return "Composite transformed"
    return "Precast gross"


def _active_girder_section_family_label() -> str:
    if _active_girder_section_family() == "precast_composite_girder":
        return "Precast Composite Girder"
    return "General / Non-composite Girder"


def _active_is_precast_i_girder() -> bool:
    """Return whether the active shared bridge preset is the Precast I-Girder.

    Composite-capable U-, box-, and plank-girder presets share the broader
    ``precast_composite_girder`` family for SLS routing.  The Construction-ULS
    automation introduced by IGIRDER.ULS1 is intentionally narrower and must
    not silently change those other member workflows.
    """

    preset_key = str(st.session_state.get("section_preset_key") or "").strip()
    if preset_key:
        return preset_key == "parametric_i_girder"
    preset_name = str(st.session_state.get("section_preset_name") or "").strip().casefold()
    return "i-girder" in preset_name or "i girder" in preset_name


def _beam_sls_basis_for_stage(stage: object, existing_basis: object = "") -> str:
    """Return recommended section basis when a row has no useful basis yet."""

    label = _beam_sls_stage_label(stage)
    existing = "" if _is_blank(existing_basis) else str(existing_basis).strip()
    if existing in {"Precast gross", "Composite transformed", "User-defined"}:
        return existing
    if label in {"Transfer stage", "Construction stage"}:
        return "Precast gross"
    if label == "Service stage":
        return _active_girder_service_basis_default()
    return existing


def _normalize_beam_sls_load_table(df: pd.DataFrame) -> pd.DataFrame:
    """Return the current Beam/Girder SLS table schema.

    LOADS.SLS2A simplifies the user-facing Beam/Girder SLS workflow to three
    design stages: Transfer, Construction, and Service.  ``Load Component`` is
    retained as hidden/internal metadata so older projects and Analysis guards
    still understand what the row represents, but the editor no longer asks the
    engineer to choose component-by-component rows.
    """

    raw = pd.DataFrame(df).copy() if df is not None else pd.DataFrame(columns=BEAM_SLS_LOAD_COLUMNS)
    if "Station x (m)" not in raw.columns:
        for alias in ("Station", "x", "x (m)", "X", "X (m)", "Station_m"):
            if alias in raw.columns:
                raw["Station x (m)"] = raw[alias]
                break
    if "Stage" not in raw.columns and "Stage / Component" in raw.columns:
        raw["Stage"] = raw["Stage / Component"]
    if "Stage" not in raw.columns:
        raw["Stage"] = ""
    if "Load Component" not in raw.columns:
        raw["Load Component"] = raw.get("Component", "")
        if "Stage / Component" in raw.columns:
            raw["Load Component"] = raw["Load Component"].where(
                ~raw["Load Component"].map(_is_blank),
                "Total SLS resultant",
            )
    raw["Stage"] = raw["Stage"].map(_beam_sls_stage_label)
    raw["Load Component"] = [
        _beam_sls_component_for_stage(stage, component)
        for stage, component in zip(raw["Stage"], raw["Load Component"], strict=False)
    ]
    if "Section Basis" not in raw.columns:
        raw["Section Basis"] = ""
    raw["Section Basis"] = [
        _beam_sls_basis_for_stage(stage, basis)
        for stage, basis in zip(raw["Stage"], raw["Section Basis"], strict=False)
    ]
    return _stringify_table(raw, BEAM_SLS_LOAD_COLUMNS)


def _beam_sls_stage_key(stage_label: str) -> str:
    """Return a stable Streamlit key suffix for one Beam/Girder SLS stage tab."""

    label = _beam_sls_stage_label(stage_label)
    if label == "Transfer stage":
        return "transfer"
    if label == "Construction stage":
        return "construction"
    if label == "Service stage":
        return "service"
    return "user_defined"


def _beam_sls_stage_input_specs() -> list[dict[str, str]]:
    """Commercial three-stage Beam/Girder SLS load-input tabs.

    LOADS.SLS2C aligns Loads with Analysis: engineers input by design stage,
    while the project data remains one normalized SLS load table.
    """

    service_basis = _active_girder_service_basis_default()
    service_family = _active_girder_section_family_label()
    service_action = (
        "Total SLS resultant including SDL and LL+IM on composite basis"
        if service_basis == "Composite transformed"
        else "Total SLS resultant including SDL and LL+IM on gross/non-composite basis"
    )
    service_note = (
        "Final service action: total SLS resultant including SDL and LL+IM. Use Composite transformed for Precast Composite Girder; do not include prestress again here."
        if service_basis == "Composite transformed"
        else "Final service action: total SLS resultant including SDL and LL+IM. General / Non-composite Girder uses the gross section basis unless the engineer defines composite action separately."
    )

    return [
        {
            "stage": "Transfer stage",
            "title": "Transfer stage",
            "case_name": "SLS-TR",
            "basis": "Precast gross",
            "action": "Precast girder self-weight only",
            "note": "Transfer external action: precast girder self-weight only; include Pe_transfer/initial prestress in Analysis.",
        },
        {
            "stage": "Construction stage",
            "title": "Construction stage",
            "case_name": "SLS-CONST",
            "basis": "Precast gross",
            "action": "Precast girder self-weight + wet deck/topping",
            "note": "Construction action: precast girder self-weight plus wet deck/topping before composite action.",
        },
        {
            "stage": "Service stage",
            "title": "Service stage",
            "case_name": "SLS-SERV",
            "basis": service_basis,
            "action": service_action,
            "note": f"{service_note} Active section family: {service_family}.",
        },
    ]


def _beam_sls_stage_spec(stage_label: str) -> dict[str, str]:
    """Return stage-tab metadata, falling back to an engineer-defined stage."""

    normalized = _beam_sls_stage_label(stage_label)
    for spec in _beam_sls_stage_input_specs():
        if spec["stage"] == normalized:
            return spec
    return {
        "stage": normalized or "User-defined",
        "title": normalized or "User-defined",
        "case_name": "SLS-USER",
        "basis": "User-defined",
        "action": "Engineer-defined service action",
        "note": "Engineer-defined SLS action; confirm stage, section basis, and prestress state before relying on preview status.",
    }


def _beam_sls_default_row_for_stage(stage_label: str) -> dict[str, object]:
    """Return one default backend row for a Beam/Girder SLS stage."""

    spec = _beam_sls_stage_spec(stage_label)
    stage = spec["stage"]
    return {
        "Active": True,
        "Station x (m)": 0.0,
        "Case Name": spec["case_name"],
        "Stage": stage,
        "Load Component": _beam_sls_component_for_stage(stage),
        "Section Basis": _beam_sls_basis_for_stage(stage, spec["basis"]),
        "N": 0.0,
        "Mx": 0.0,
        "My": 0.0,
        "Vy": 0.0,
        "Vx": 0.0,
        "T": 0.0,
        "Note": spec["note"],
    }


def _beam_sls_stage_editor_rows(table: pd.DataFrame, stage_label: str) -> pd.DataFrame:
    """Return the editor-visible rows for one Beam/Girder SLS stage tab."""

    normalized = _normalize_beam_sls_load_table(table)
    stage = _beam_sls_stage_label(stage_label)
    stage_rows = normalized[normalized["Stage"].map(_beam_sls_stage_label) == stage].copy()
    if stage_rows.empty:
        stage_rows = pd.DataFrame([_beam_sls_default_row_for_stage(stage)], columns=BEAM_SLS_LOAD_COLUMNS)
    return _stringify_table(stage_rows, BEAM_SLS_STAGE_EDITOR_COLUMNS).reset_index(drop=True)


def _beam_sls_table_after_stage_edit(table: pd.DataFrame, stage_label: str, edited_stage_rows: pd.DataFrame) -> pd.DataFrame:
    """Merge one stage-tab edit back into the single Beam/Girder SLS table.

    The UI is split by stage for clarity, but project storage intentionally
    remains the existing single-table schema so Analysis, save/load, and older
    tests do not need a risky data-model migration.
    """

    stage = _beam_sls_stage_label(stage_label)
    normalized = _normalize_beam_sls_load_table(table)
    keep_rows = normalized[normalized["Stage"].map(_beam_sls_stage_label) != stage].copy()
    edited = _stringify_table(pd.DataFrame(edited_stage_rows), BEAM_SLS_STAGE_EDITOR_COLUMNS)

    new_rows: list[dict[str, object]] = []
    for _, raw_row in edited.iterrows():
        has_case = not _is_blank(raw_row.get("Case Name"))
        has_action = any(not _is_blank(raw_row.get(column)) for column in ("N", "Mx", "My", "Vy", "Vx", "T"))
        has_note = not _is_blank(raw_row.get("Note"))
        if not has_case and not has_action and not has_note:
            continue
        row = {column: raw_row.get(column, "") for column in BEAM_SLS_STAGE_EDITOR_COLUMNS}
        row["Stage"] = stage
        row["Load Component"] = _beam_sls_component_for_stage(stage)
        row["Section Basis"] = _beam_sls_basis_for_stage(stage, row.get("Section Basis"))
        new_rows.append({column: row.get(column, "") for column in BEAM_SLS_LOAD_COLUMNS})

    if not new_rows:
        new_rows.append(_beam_sls_default_row_for_stage(stage))

    merged = pd.concat([keep_rows, pd.DataFrame(new_rows, columns=BEAM_SLS_LOAD_COLUMNS)], ignore_index=True)
    order = {"Transfer stage": 0, "Construction stage": 1, "Service stage": 2, "User-defined": 3}
    merged["__stage_order"] = merged["Stage"].map(lambda value: order.get(_beam_sls_stage_label(value), 99))
    merged["__station_order"] = merged["Station x (m)"].map(_station_sort_value)
    merged = merged.sort_values(["__stage_order", "__station_order", "Case Name"], kind="stable").drop(columns=["__stage_order", "__station_order"])
    return _normalize_beam_sls_load_table(merged)




def _default_column_uls_load_table() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Active": True, "Case Name": "ULS-01", "Pu": 1000.0, "Mux": 100.0, "Muy": 50.0, "Vux": 0.0, "Vuy": 0.0, "Tu": 0.0, "Note": "PMM + shear design demand"},
            {"Active": True, "Case Name": "ULS-02", "Pu": 1200.0, "Mux": 120.0, "Muy": 60.0, "Vux": 0.0, "Vuy": 0.0, "Tu": 0.0, "Note": "Alternate ULS combo"},
        ],
        columns=COLUMN_ULS_LOAD_COLUMNS,
    )


def _default_column_sls_load_table() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Active": True, "Case Name": "SLS-01", "P": 700.0, "Mx": 70.0, "My": 35.0, "Note": "Service stress resultant"},
        ],
        columns=COLUMN_SLS_LOAD_COLUMNS,
    )


def _beam_uls_primary_case_name(workflow_key: str) -> str:
    return "ACI19-ULS-2" if workflow_key == "building" else "Strength I"


def _beam_uls_primary_case_note(workflow_key: str) -> str:
    if workflow_key == "building":
        return "Primary gravity combo: U = 1.2D + 1.6L + 0.5(Lr/S/R). Enter factored station resultants."
    return "Primary AASHTO gravity strength combo. Enter factored station resultants from Strength I."


def _beam_uls_template_row(case_name: str, *, station_m: float = 0.0, note: str = "", active: bool = False) -> dict[str, Any]:
    """Return a safe Beam/Girder ULS template row.

    Numeric demands are intentionally zero and Active defaults to False so a
    fresh project cannot accidentally create fake design demand in Analysis.
    """

    return {
        "Active": bool(active),
        "Station x (m)": float(station_m),
        "Case Name": case_name,
        "Mux": 0.0,
        "Vuy": 0.0,
        "Tu": 0.0,
        "Muy": 0.0,
        "Vux": 0.0,
        "Nu": 0.0,
        "Note": note or "Template row — enter factored ULS demand and set Active when verified.",
    }


def _default_beam_uls_load_table(workflow_key: str = "bridge") -> pd.DataFrame:
    """Return the minimal safe Beam/Girder ULS table for the active workflow."""

    case_name = _beam_uls_primary_case_name(workflow_key)
    note = _beam_uls_primary_case_note(workflow_key)
    return pd.DataFrame([_beam_uls_template_row(case_name, note=note, active=False)], columns=BEAM_ULS_LOAD_COLUMNS)


def _default_beam_sls_load_table() -> pd.DataFrame:
    """Return the default three-stage Beam/Girder SLS table for the active section family."""

    return pd.DataFrame(
        [_beam_sls_default_row_for_stage(spec["stage"]) for spec in _beam_sls_stage_input_specs()],
        columns=BEAM_SLS_LOAD_COLUMNS,
    )


def _beam_uls_mode_index(value: object) -> int:
    text = str(value or "").strip()
    return BEAM_ULS_INPUT_MODE_OPTIONS.index(text) if text in BEAM_ULS_INPUT_MODE_OPTIONS else 0


def _beam_uls_station_template_values(span_length_m: float | None) -> list[float]:
    try:
        span = float(span_length_m) if span_length_m is not None else 20.0
    except (TypeError, ValueError):
        span = 20.0
    if span <= 0.0:
        span = 20.0
    return [0.0, span / 4.0, span / 2.0, 3.0 * span / 4.0, span]


def _beam_uls_template_case_names(workflow_key: str, mode: str) -> list[tuple[str, str]]:
    """Return case labels/notes for the selected ULS input mode."""

    if mode == BEAM_ULS_INPUT_MODE_ENVELOPE:
        return [
            ("ULS Envelope Mu+", "Envelope row for positive flexure demand."),
            ("ULS Envelope Mu-", "Envelope row for negative flexure demand."),
            ("ULS Envelope Vu", "Envelope row for governing shear demand."),
            ("ULS Envelope Tu", "Envelope row for governing torsion demand, if applicable."),
        ]
    if mode == BEAM_ULS_INPUT_MODE_REVIEW:
        primary = _beam_uls_primary_case_name(workflow_key)
        return [(primary, "Governing-only input. Engineering review required: confirm omitted combinations do not govern any station/check.")]
    if mode == BEAM_ULS_INPUT_MODE_FULL and workflow_key == "building":
        return [
            ("ACI19-ULS-1", "U = 1.4D"),
            ("ACI19-ULS-2", "U = 1.2D + 1.6L + 0.5(Lr/S/R)"),
            ("ACI19-ULS-3", "U = 1.2D + 1.6(Lr/S/R) + (1.0L or 0.5W)"),
            ("ACI19-ULS-4", "U = 1.2D + 1.0W + 1.0L + 0.5(Lr/S/R)"),
            ("ACI19-ULS-5", "U = 1.2D + 1.0E + 1.0L + 0.2S"),
            ("ACI19-ULS-6", "U = 0.9D + 1.0W"),
            ("ACI19-ULS-7", "U = 0.9D + 1.0E"),
        ]
    if mode == BEAM_ULS_INPUT_MODE_FULL:
        return [
            ("Strength I", "AASHTO LRFD primary gravity/live-load strength combo."),
            ("Strength III", "AASHTO LRFD wind-on-structure strength combo where applicable."),
            ("Strength V", "AASHTO LRFD live load plus wind strength combo where applicable."),
            ("Extreme Event I", "Extreme event seismic/other project-specific event where applicable."),
            ("Extreme Event II", "Extreme event collision/vessel/ice or project-specific event where applicable."),
        ]
    primary = _beam_uls_primary_case_name(workflow_key)
    return [(primary, _beam_uls_primary_case_note(workflow_key))]


def _beam_uls_template_table(workflow_key: str, mode: str, *, span_length_m: float | None = None, compact: bool = False) -> pd.DataFrame:
    """Return a safe inactive ULS station-resultant template for UI/download."""

    stations = [0.0] if compact else _beam_uls_station_template_values(span_length_m)
    rows: list[dict[str, Any]] = []
    for case_name, note in _beam_uls_template_case_names(workflow_key, mode):
        for station in stations:
            rows.append(_beam_uls_template_row(case_name, station_m=station, note=note, active=False))
    return _stringify_table(pd.DataFrame(rows, columns=BEAM_ULS_LOAD_COLUMNS), BEAM_ULS_LOAD_COLUMNS)


def _is_old_fake_beam_uls_default(df: pd.DataFrame) -> bool:
    if len(df) != 1:
        return False
    row = df.iloc[0]
    return (
        _to_bool(row.get("Active"), default=False)
        and str(row.get("Case Name") or "").strip() == "ULS-G1"
        and _to_float(row.get("Mux")) == 1000.0
        and _to_float(row.get("Vuy")) == 250.0
        and "Flexure/shear/torsion design resultant" in str(row.get("Note") or "")
    )


def _is_safe_placeholder_beam_uls_table(df: pd.DataFrame) -> bool:
    if df.empty:
        return True
    if len(df) > 10:
        return False
    for _, row in df.iterrows():
        if _to_bool(row.get("Active"), default=False):
            return False
        note = str(row.get("Note") or "")
        if "Template" not in note and "Primary" not in note and "Governing-only" not in note and "Envelope" not in note and "AASHTO" not in note and "U =" not in note:
            return False
        for column in ["Mux", "Vuy", "Tu", "Muy", "Vux", "Nu"]:
            value = _to_float(row.get(column))
            if value is not None and abs(value) > 1.0e-12:
                return False
    return True


def _ensure_beam_uls_default_template_for_workflow(workflow_key: str) -> None:
    """Migrate old fake default rows to a safe inactive workflow-specific template."""

    current = _stringify_table(pd.DataFrame(st.session_state.get("beam_uls_loads_table")), BEAM_ULS_LOAD_COLUMNS)
    if _is_old_fake_beam_uls_default(current):
        st.session_state["beam_uls_loads_table"] = _default_beam_uls_load_table(workflow_key)
        return
    if _is_safe_placeholder_beam_uls_table(current) and len(current) <= 1:
        current_case = str(current.iloc[0].get("Case Name") if not current.empty else "")
        expected_case = _beam_uls_primary_case_name(workflow_key)
        primary_cases = {"Strength I", "ACI19-ULS-2", ""}
        if current_case in primary_cases and current_case != expected_case:
            st.session_state["beam_uls_loads_table"] = _default_beam_uls_load_table(workflow_key)


def _beam_uls_mode_guidance(workflow_key: str, mode: str) -> tuple[str, str]:
    primary = _beam_uls_primary_case_name(workflow_key)
    if mode == BEAM_ULS_INPUT_MODE_MINIMUM:
        return (
            "Minimum design input",
            f"Default combo is {primary}. Use this for ordinary gravity-controlled girder design; add more combinations if wind, seismic, torsion, uplift, special loads, or support-region checks may govern.",
        )
    if mode == BEAM_ULS_INPUT_MODE_ENVELOPE:
        return (
            "Governing envelope input",
            "Use this when CSiBridge/SAP/ETABS/Excel has already enveloped factored station resultants separately for Mu, Vu, and Tu.",
        )
    if mode == BEAM_ULS_INPUT_MODE_FULL:
        return (
            "Full combination input",
            "Use this when the project requires explicit review of multiple strength combinations. Analysis will read all Active rows and find governing demand.",
        )
    return (
        "Governing-only input — engineering review",
        "Use only when an external model/report has already proven the selected combination governs all relevant flexure, shear, torsion, and station checks.",
    )


def _render_beam_uls_input_mode_panel(*, workflow_key: str, key_prefix: str, span_length_m: float | None) -> tuple[str, pd.DataFrame]:
    stored_mode = st.session_state.get(f"{key_prefix}_{BEAM_ULS_INPUT_MODE_STATE_KEY}") or st.session_state.get(BEAM_ULS_INPUT_MODE_STATE_KEY)
    mode = st.selectbox(
        "ULS input mode",
        BEAM_ULS_INPUT_MODE_OPTIONS,
        index=_beam_uls_mode_index(stored_mode),
        key=f"{key_prefix}_{BEAM_ULS_INPUT_MODE_STATE_KEY}",
        help="Controls the default/downloadable ULS station-resultant template. The editable table still allows adding rows manually.",
    )
    st.session_state[BEAM_ULS_INPUT_MODE_STATE_KEY] = mode
    title, detail = _beam_uls_mode_guidance(workflow_key, mode)
    if mode == BEAM_ULS_INPUT_MODE_REVIEW:
        st.warning(f"{title}: {detail}")
    else:
        st.info(f"{title}: {detail}")
    st.caption(
        "ULS Loads require factored station resultants from strength load combinations. "
        "Do not enter LL-only effects here unless the row is clearly marked as audit-only."
    )
    template = _beam_uls_template_table(workflow_key, mode, span_length_m=span_length_m, compact=False)
    reset_cols = st.columns([1, 3])
    with reset_cols[0]:
        if st.button("Reset to selected template", use_container_width=True, key=f"{key_prefix}_reset_uls_template"):
            st.session_state["beam_uls_loads_table"] = _beam_uls_template_table(workflow_key, mode, span_length_m=span_length_m, compact=True)
            st.success("ULS table reset to the selected safe inactive template. Enter factored demands and set Active when verified.")
            st.rerun()
    with reset_cols[1]:
        st.caption("Template rows are inactive by default to prevent fake design demand. Set Active only after entering verified factored Mu/Vu/Tu values.")
    return mode, template


def _split_mixed_editor_table_to_column_tables(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    editor_df = _normalize_editor_dataframe(df)
    uls_rows: list[dict[str, Any]] = []
    sls_rows: list[dict[str, Any]] = []
    for _, row in editor_df.iterrows():
        if _row_is_blank(row):
            continue
        limit_state = _normalize_limit_state(row.get("Limit State")) or str(row.get("Limit State") or "").strip()
        if limit_state == "SLS":
            sls_rows.append(
                {
                    "Active": _to_bool(row.get("Active"), default=True),
                    "Case Name": row.get("Case Name", ""),
                    "P": row.get("Pu", ""),
                    "Mx": row.get("Mux", ""),
                    "My": row.get("Muy", ""),
                    "Note": row.get("Note", ""),
                }
            )
        else:
            uls_rows.append(
                {
                    "Active": _to_bool(row.get("Active"), default=True),
                    "Case Name": row.get("Case Name", ""),
                    "Pu": row.get("Pu", ""),
                    "Mux": row.get("Mux", ""),
                    "Muy": row.get("Muy", ""),
                    "Vux": 0.0,
                    "Vuy": 0.0,
                    "Tu": 0.0,
                    "Note": row.get("Note", ""),
                }
            )
    return (
        _stringify_table(pd.DataFrame(uls_rows) if uls_rows else _default_column_uls_load_table(), COLUMN_ULS_LOAD_COLUMNS),
        _stringify_table(pd.DataFrame(sls_rows) if sls_rows else _default_column_sls_load_table(), COLUMN_SLS_LOAD_COLUMNS),
    )


def _column_workflow_tables_to_legacy_editor_table(uls_df: pd.DataFrame, sls_df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    uls_df = _stringify_table(uls_df, COLUMN_ULS_LOAD_COLUMNS)
    sls_df = _stringify_table(sls_df, COLUMN_SLS_LOAD_COLUMNS)
    for _, row in uls_df.iterrows():
        rows.append(
            {
                "Active": _to_bool(row.get("Active"), default=True),
                "Case Name": row.get("Case Name", ""),
                "Limit State": "ULS",
                "Pu": row.get("Pu", ""),
                "Mux": row.get("Mux", ""),
                "Muy": row.get("Muy", ""),
                "Note": row.get("Note", ""),
            }
        )
    for _, row in sls_df.iterrows():
        rows.append(
            {
                "Active": _to_bool(row.get("Active"), default=True),
                "Case Name": row.get("Case Name", ""),
                "Limit State": "SLS",
                "Pu": row.get("P", ""),
                "Mux": row.get("Mx", ""),
                "Muy": row.get("My", ""),
                "Note": row.get("Note", ""),
            }
        )
    return _normalize_editor_dataframe(pd.DataFrame(rows, columns=EDITOR_COLUMNS))


def _ensure_workflow_load_tables_initialized() -> None:
    if "column_uls_loads_table" not in st.session_state or "column_sls_loads_table" not in st.session_state:
        uls_df, sls_df = _split_mixed_editor_table_to_column_tables(st.session_state.get("loads_table", _default_load_table()))
        st.session_state.setdefault("column_uls_loads_table", uls_df)
        st.session_state.setdefault("column_sls_loads_table", sls_df)
    if "beam_uls_loads_table" not in st.session_state:
        st.session_state["beam_uls_loads_table"] = _default_beam_uls_load_table()
    if "beam_sls_loads_table" not in st.session_state:
        st.session_state["beam_sls_loads_table"] = _default_beam_sls_load_table()
    if CROSSBEAM_ULS_LOAD_TABLE_KEY not in st.session_state:
        st.session_state[CROSSBEAM_ULS_LOAD_TABLE_KEY] = pd.DataFrame(
            [{
                "Active": False,
                "Station s (m)": 0.0,
                "Check Point": "",
                "Case Name": "ULS-01",
                "P": 0.0,
                "V2": 0.0,
                "T": 0.0,
                "M3": 0.0,
                "Note": "Import selected factored final-stage ULS forces.",
            }],
            columns=CROSSBEAM_ULS_LOAD_COLUMNS,
        )
    if CROSSBEAM_SLS_LOAD_TABLE_KEY not in st.session_state:
        st.session_state[CROSSBEAM_SLS_LOAD_TABLE_KEY] = pd.DataFrame(
            [
                _crossbeam_sls_stage_default_row("Transfer stage"),
                _crossbeam_sls_stage_default_row("Final service stage"),
            ],
            columns=CROSSBEAM_SLS_LOAD_COLUMNS,
        )
    if CB_STATION_FORCE_CONTRACT_KEY not in st.session_state:
        st.session_state[CB_STATION_FORCE_CONTRACT_KEY] = default_station_force_contract(
            effective_prestress_link=st.session_state.get(CB_EFFECTIVE_PRESTRESS_LOADS_LINK_KEY)
        )


def _sync_workflow_load_tables_metadata() -> None:
    from concrete_pmm_pro.io.girder_load_bank import save_active
    save_active(st.session_state)
    from concrete_pmm_pro.io.girder_sls_import import save_active as save_sls
    save_sls(st.session_state)
    metadata = dict(st.session_state.get("project_metadata", {}) or {})
    workflow_tables: dict[str, list[dict[str, Any]]] = {}
    for key in WORKFLOW_LOAD_TABLE_KEYS:
        value = st.session_state.get(key)
        if value is None:
            continue
        workflow_tables[key] = pd.DataFrame(value).to_dict(orient="records")
    if workflow_tables:
        metadata["workflow_load_tables"] = workflow_tables
    contract = st.session_state.get(CB_STATION_FORCE_CONTRACT_KEY)
    if isinstance(contract, dict):
        metadata[CB_STATION_FORCE_CONTRACT_KEY] = canonical_station_force_contract(
            contract,
            effective_prestress_link=st.session_state.get(CB_EFFECTIVE_PRESTRESS_LOADS_LINK_KEY),
        )
    link = st.session_state.get(CB_EFFECTIVE_PRESTRESS_LOADS_LINK_KEY)
    if isinstance(link, dict):
        metadata[CB_EFFECTIVE_PRESTRESS_LOADS_LINK_KEY] = canonical_effective_prestress_link(link)
    st.session_state["project_metadata"] = metadata


def _workflow_table_result(
    df: pd.DataFrame,
    *,
    table_name: str,
    numeric_columns: list[str],
    unique_key_columns: list[str] | None = None,
) -> LoadParseResult:
    errors: list[str] = []
    warnings: list[str] = []
    seen_keys: set[tuple[str, ...]] = set()
    key_columns = unique_key_columns or ["Case Name"]
    nonblank_rows = 0
    active_rows = 0
    valid_rows: list[LoadCase] = []
    for index, row in df.iterrows():
        row_number = int(index) + 1
        identity_blank = all(_is_blank(row.get(column)) for column in key_columns)
        if identity_blank and all(_is_blank(row.get(column)) for column in numeric_columns):
            continue
        nonblank_rows += 1
        name = str(row.get("Case Name") or "").strip()
        if not name:
            errors.append(f"{table_name} row {row_number}: Case Name cannot be blank.")
            continue
        for column in key_columns:
            if column == "Active":
                continue
            if _is_blank(row.get(column)):
                errors.append(f"{table_name} row {row_number}: {column} cannot be blank.")
        row_key = tuple(str(row.get(column) or "").strip().casefold() for column in key_columns)
        if row_key in seen_keys:
            key_label = ", ".join(f"{column}={row.get(column)}" for column in key_columns)
            errors.append(f"{table_name} row {row_number}: Duplicate row key ({key_label}).")
            continue
        seen_keys.add(row_key)
        for column in numeric_columns:
            if _to_float(row.get(column)) is None:
                errors.append(f"{table_name} row {row_number}: {column} must be numeric.")
        if _to_bool(row.get("Active"), default=True):
            active_rows += 1
        valid_rows.append(LoadCase(name=name, active=_to_bool(row.get("Active"), default=True), load_type="Other"))
    if nonblank_rows and active_rows == 0:
        warnings.append(f"{table_name}: no active rows are selected.")
    return LoadParseResult(
        load_cases=valid_rows,
        errors=errors,
        warnings=warnings,
        info=[f"{table_name}: {active_rows} active row(s), {nonblank_rows} non-blank row(s)."],
    )


def _beam_sls_stage_basis_warnings(df: pd.DataFrame) -> list[str]:
    """Return engineering guidance warnings for Beam/Girder SLS stage rows.

    LOADS.SLS2A uses a commercial three-stage input model rather than making
    the engineer choose detailed load components in the default editor.  The
    guard now checks whether each stage uses the expected section basis while
    treating the Service-stage Total SLS resultant as the normal intended input
    for quick/final-service preview.
    """

    table = _normalize_beam_sls_load_table(df)
    warnings: list[str] = []
    for index, row in table.iterrows():
        if not _to_bool(row.get("Active"), default=True):
            continue
        if _is_blank(row.get("Case Name")) and all(_is_blank(row.get(column)) for column in ("N", "Mx", "My", "Vy", "Vx", "T")):
            continue

        row_number = int(index) + 1
        case_name = str(row.get("Case Name") or f"Row {row_number}").strip() or f"Row {row_number}"
        stage = _beam_sls_stage_label(row.get("Stage"))
        basis = str(row.get("Section Basis") or "").strip()
        prefix = f"Beam/Girder SLS row {row_number} ({case_name})"

        if stage in {"Transfer stage", "Construction stage"} and basis == "Composite transformed":
            warnings.append(
                f"{prefix}: {stage} should normally use the Precast gross section basis. "
                "Composite transformed properties are normally for final service after composite action."
            )
        service_default_basis = _active_girder_service_basis_default()
        if stage == "Service stage" and basis != service_default_basis and basis in {"Precast gross", "Composite transformed"}:
            warnings.append(
                f"{prefix}: Service stage normally uses the {service_default_basis} section basis for the active "
                f"{_active_girder_section_family_label()} selection."
            )
        if stage == "Transfer stage":
            note = str(row.get("Note") or "").casefold()
            if "prestress" not in note and "pe_transfer" not in note:
                warnings.append(
                    f"{prefix}: transfer stress must include Pe_transfer / initial prestress in Analysis; "
                    "the Loads row should contain only external girder self-weight action."
                )

    return warnings


def _default_load_table() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Active": True, "Case Name": "ULS-01", "Limit State": "ULS", "Pu": 1000.0, "Mux": 100.0, "Muy": 50.0, "Note": ""},
            {"Active": True, "Case Name": "ULS-02", "Limit State": "ULS", "Pu": 1200.0, "Mux": 120.0, "Muy": 60.0, "Note": ""},
            {"Active": True, "Case Name": "SLS-01", "Limit State": "SLS", "Pu": 700.0, "Mux": 70.0, "Muy": 35.0, "Note": ""},
        ],
        columns=EDITOR_COLUMNS,
    )


def _excel_template_dataframe() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Active": True, "Case Name": "ULS-01", "Limit State": "ULS", "Pu": 2500, "Mux": 120, "Muy": -350, "Note": "Governing strength combo"},
            {"Active": True, "Case Name": "ULS-02", "Limit State": "ULS", "Pu": 1800, "Mux": -95, "Muy": 410, "Note": "Alternate biaxial combo"},
            {"Active": True, "Case Name": "SLS-01", "Limit State": "SLS", "Pu": 1500, "Mux": 70, "Muy": -220, "Note": "Service stress combo"},
        ],
        columns=EDITOR_COLUMNS,
    )


def _excel_template_bytes() -> bytes:
    """Return an XLSX load import template for users to fill in Excel."""
    output = BytesIO()
    template = _excel_template_dataframe()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        template.to_excel(writer, sheet_name="Load Cases", index=False)
        guide = pd.DataFrame(
            [
                {"Field": "Active", "Instruction": "TRUE/FALSE. Blank is treated as TRUE during import."},
                {"Field": "Case Name", "Instruction": "Required unique load case or combination name."},
                {"Field": "Limit State", "Instruction": "Use ULS or SLS. Aliases such as Strength/Service are normalized."},
                {"Field": "Pu", "Instruction": "Axial force in the selected Force unit. Compression is positive."},
                {"Field": "Mux", "Instruction": "Moment about x-axis in the selected Moment unit."},
                {"Field": "Muy", "Instruction": "Moment about y-axis in the selected Moment unit."},
                {"Field": "Note", "Instruction": "Optional. Not used in calculation."},
            ]
        )
        guide.to_excel(writer, sheet_name="Instructions", index=False)
    return output.getvalue()


WORKFLOW_IMPORT_ALIASES: dict[str, tuple[str, ...]] = {
    "Active": ("Active", "Use", "Use?", "Selected", "Include"),
    "Station x (m)": ("Station x (m)", "Station s (m)", "Station", "s", "s (m)", "x", "x (m)", "X", "X (m)", "Distance", "Distance (m)", "Location", "Location (m)"),
    "Station s (m)": ("Station s (m)", "Station x (m)", "Station", "s", "s (m)", "x", "x (m)", "Distance", "Distance (m)", "Location", "Location (m)"),
    "Case Name": ("Case Name", "Combo Name", "Load Case", "Loadcase", "OutputCase", "Case", "Name"),
    "Check Point": ("Check Point", "Location Label", "Design Point", "Point", "Check Location", "Side"),
    "Limit State": ("Limit State", "Load Type", "Type"),
    "Stage": ("Stage", "Check Stage", "Stage / Component"),
    "Load Component": ("Load Component", "Component", "Stage / Component"),
    "Section Basis": ("Section Basis", "Basis", "Section", "Stress Basis"),
    "Pu": ("Pu", "P", "Axial", "Axial Force", "Nu"),
    "P": ("P", "Pu", "Axial", "Axial Force", "N", "Nu"),
    "N": ("N", "P", "Pu", "Axial", "Axial Force", "Nu"),
    "Mux": ("Mux", "Mx", "M3", "Moment x", "Moment X"),
    "Mx": ("Mx", "Mux", "M3", "Moment x", "Moment X"),
    "Muy": ("Muy", "My", "M2", "Moment y", "Moment Y"),
    "My": ("My", "Muy", "M2", "Moment y", "Moment Y"),
    "Vux": ("Vux", "Vx", "Shear x", "Shear X"),
    "Vx": ("Vx", "Vux", "Shear x", "Shear X"),
    "Vuy": ("Vuy", "Vy", "Shear y", "Shear Y"),
    "Vy": ("Vy", "Vuy", "Shear y", "Shear Y"),
    "Tu": ("Tu", "T", "Torsion"),
    "T": ("T", "Tu", "Torsion"),
    "Nu": ("Nu", "N", "P", "Pu", "Axial", "Axial Force"),
    "Step Type": ("Step Type", "StepType", "Step", "Output Step Type"),
    "Step Num": ("Step Num", "StepNum", "Step Number", "Output Step Num"),
    "FEA Object": ("FEA Object", "Object", "Obj", "Frame", "Frame Object", "Section Cut"),
    "FEA Element": ("FEA Element", "Element", "Elm", "Elm ID", "Element ID"),
    "End / Side": ("End / Side", "End", "Side", "End Side", "Output End", "Location Side"),
    "Section ID": ("Section ID", "Section", "Section Name", "Property", "Property Name"),
    "V2": ("V2", "Vy", "V", "Shear 2", "Shear V2"),
    "M3": ("M3", "Mx", "M", "Moment 3", "Moment M3"),
    "Note": ("Note", "Notes", "Description", "Remarks", "Comment"),
}


EXCEL_SHEET_INVALID_CHARS = re.compile(r"[:\\/?*\[\]]")


def _safe_excel_sheet_name(sheet_name: str, *, fallback: str = "Load Template") -> str:
    """Return a worksheet title accepted by Excel/openpyxl.

    Excel worksheet names may not contain ``: / ? * [ ] and backslash`` and may not exceed 31
    characters.  Some user-facing table names intentionally contain slashes,
    such as "Beam/Girder ULS".  Those titles are fine in the UI but must be
    sanitized before creating a downloadable XLSX template; otherwise the Loads
    page can fail before the user even opens the import expander.
    """

    cleaned = EXCEL_SHEET_INVALID_CHARS.sub(" ", str(sheet_name or "")).strip()
    cleaned = " ".join(cleaned.split())
    if cleaned.lower().endswith(" import"):
        cleaned = cleaned[:-7].strip()
    if not cleaned:
        cleaned = fallback
    return cleaned[:31]


def _workflow_template_bytes(template: pd.DataFrame, *, sheet_name: str, instructions: list[dict[str, str]]) -> bytes:
    """Return an XLSX workflow-specific load template."""

    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        template.to_excel(writer, sheet_name=_safe_excel_sheet_name(sheet_name), index=False)
        pd.DataFrame(instructions).to_excel(writer, sheet_name="Instructions", index=False)
    return output.getvalue()


def _workflow_template_instructions(columns: list[str]) -> list[dict[str, str]]:
    instructions: list[dict[str, str]] = []
    for column in columns:
        if column == "Active":
            text = "TRUE/FALSE. Template rows may be FALSE by default; set TRUE only after entering verified demands. Blank is treated as TRUE during import."
        elif column in {"Station x (m)", "Station s (m)"}:
            text = "Physical station along the member in metres. Required for station-based load resultants."
        elif column == "Case Name":
            text = "Load case / combination name. Use the exact external FEA case/combination name; the same case may repeat at different stations."
        elif column == "Check Point":
            text = "Optional design-location label, such as C1-Left, C1-Right, or Midspan. Required only when more than one selected row shares the same Case/Stage/Station."
        elif column in {"Pu", "P", "N", "Nu", "Vux", "Vuy", "Vx", "Vy", "V2"}:
            text = "Force in the selected force unit. Compression is positive for axial force columns."
        elif column in {"Mux", "Muy", "Mx", "My", "Tu", "T", "M3"}:
            text = "Moment/torsion in the selected moment unit."
        elif column == "Section Basis":
            text = "Use Precast gross or Composite transformed. Stage tab defaults are recommended."
        elif column == "Note":
            text = "Optional engineering note."
        else:
            text = "Fill as shown in the template."
        instructions.append({"Field": column, "Instruction": text})
    return instructions


def _sample_workflow_template(table_name: str, columns: list[str], *, stage_label: str | None = None) -> pd.DataFrame:
    """Return a paste-friendly sample template for a specific load input table."""

    if table_name == "Column/Pier SLS":
        rows = [
            {"Active": True, "Case Name": "SLS-01", "P": 700.0, "Mx": 70.0, "My": 35.0, "Note": "Service stress resultant"},
            {"Active": True, "Case Name": "SLS-02", "P": 850.0, "Mx": -40.0, "My": 55.0, "Note": "Alternate service case"},
        ]
    elif table_name == "Beam/Girder ULS":
        return _beam_uls_template_table("bridge", BEAM_ULS_INPUT_MODE_MINIMUM, span_length_m=20.0, compact=False)
    elif table_name == "Beam/Girder SLS":
        spec = _beam_sls_stage_spec(stage_label or "Service stage")
        stage = spec["stage"]
        rows = [
            {
                "Active": True,
                "Station x (m)": 0.0,
                "Case Name": spec["case_name"],
                "Section Basis": spec["basis"],
                "N": 0.0,
                "Mx": 0.0,
                "My": 0.0,
                "Vy": 0.0,
                "Vx": 0.0,
                "T": 0.0,
                "Note": spec["note"],
            },
            {
                "Active": True,
                "Station x (m)": 10.0,
                "Case Name": spec["case_name"],
                "Section Basis": spec["basis"],
                "N": 0.0,
                "Mx": 500.0,
                "My": 0.0,
                "Vy": 0.0,
                "Vx": 0.0,
                "T": 0.0,
                "Note": "Station-based imported row",
            },
        ]
    else:
        rows = []
    return _stringify_table(pd.DataFrame(rows), columns)


def _first_import_value(row: pd.Series, canonical_column: str) -> Any:
    """Return the first nonblank value from common aliases for a workflow load column."""

    aliases = WORKFLOW_IMPORT_ALIASES.get(canonical_column, (canonical_column,))
    lookup = {str(column).strip().casefold(): column for column in row.index}
    for alias in aliases:
        key = alias.strip().casefold()
        if key in lookup and not _is_blank(row.get(lookup[key])):
            return row.get(lookup[key])
    return None


def prepare_imported_workflow_load_table(
    df: pd.DataFrame,
    columns: list[str],
    *,
    default_values: dict[str, Any] | None = None,
) -> pd.DataFrame:
    """Normalize workflow-specific load imports without changing solver contracts.

    This is used only for the engineering load input tables that the user asked
    to support: Column/Pier SLS, Beam/Girder ULS, and Beam/Girder SLS.
    """

    if df is None or df.empty:
        return pd.DataFrame(columns=columns)
    defaults = dict(default_values or {})
    rows: list[dict[str, Any]] = []
    for _, raw_row in df.iterrows():
        raw_series = pd.Series(raw_row)
        candidate = {column: _first_import_value(raw_series, column) for column in columns}
        # Defaults must never turn an unrecognized source row into a load.
        if all(_is_blank(value) for key, value in candidate.items() if key != "Active"):
            continue
        for column, value in defaults.items():
            if column in candidate and _is_blank(candidate.get(column)):
                candidate[column] = value
        rows.append(candidate)
    return _stringify_table(pd.DataFrame(rows), columns).reset_index(drop=True)


def _station_sort_value(value: Any) -> float:
    parsed = _to_float(value)
    return float("inf") if parsed is None else float(parsed)


def _read_uploaded_load_table(uploaded_file: Any) -> pd.DataFrame:
    """Read a CSV/XLSX upload into a raw dataframe for validation.

    The parser is intentionally tolerant about column aliases; validation happens
    later in ``parse_load_cases_from_dataframe`` so users can preview and fix
    errors before applying imported rows to the live table.
    """
    if uploaded_file is None:
        return pd.DataFrame(columns=EDITOR_COLUMNS)

    filename = str(getattr(uploaded_file, "name", "")).lower()
    if filename.endswith(".csv"):
        return pd.read_csv(uploaded_file)
    if filename.endswith((".xlsx", ".xls")):
        return pd.read_excel(uploaded_file, sheet_name=0)
    raise ValueError("Unsupported load import file type. Please upload .xlsx or .csv.")


def prepare_imported_load_table(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize imported load rows for the editable load table.

    This function is shared by UI code and tests. It preserves the canonical
    editor columns and keeps Pu/Mux/Muy as text so thousands separators or unit
    suffixes remain paste/import friendly until validation parses them.
    """
    if df is None or df.empty:
        return pd.DataFrame(columns=EDITOR_COLUMNS)

    # Determine blank rows before normalization. Normalization intentionally
    # defaults blank Limit State to ULS and Active to True, which would make
    # purely blank Excel-formatting rows look non-blank if checked afterwards.
    raw_keep_mask = [not _row_is_blank(row) for _, row in df.iterrows()]
    if not any(raw_keep_mask):
        return pd.DataFrame(columns=EDITOR_COLUMNS)

    raw_nonblank = df.loc[raw_keep_mask].copy()
    normalized = _normalize_editor_dataframe(raw_nonblank)
    return normalized[EDITOR_COLUMNS].reset_index(drop=True)


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, float) and pd.isna(value)) or str(value).strip() == ""


def _row_is_blank(row: pd.Series) -> bool:
    columns = [
        "Case Name",
        "Combo Name",
        "Station x (m)",
        "Station",
        "x",
        "x (m)",
        "Pu",
        "Pu_kN",
        "Pu_N",
        "Mux",
        "Mux_kNm",
        "Mux_Nmm",
        "Muy",
        "Muy_kNm",
        "Muy_Nmm",
        "Mx",
        "My",
        "Limit State",
        "Load Type",
        "Note",
        "Description",
        "Remarks",
    ]
    return all(_is_blank(row.get(column)) for column in columns)


def _clean_number_text(value: Any) -> str:
    text = str(value).strip()
    # Common Excel exports may include thousands separators, non-breaking spaces,
    # or unit suffixes copied with the value. Keep this conservative so invalid
    # engineering inputs are still caught by validation.
    text = text.replace("\u00a0", "").replace(" ", "").replace(",", "")
    for suffix in ("kN-m", "kNm", "N-mm", "Nmm", "tonf-m", "tonfm", "kN", "N", "tonf"):
        if text.lower().endswith(suffix.lower()):
            text = text[: -len(suffix)]
            break
    return text


def _to_float(value: Any) -> float | None:
    if _is_blank(value):
        return 0.0
    try:
        return float(_clean_number_text(value))
    except (TypeError, ValueError):
        return None


def _to_bool(value: Any, *, default: bool = True) -> bool:
    if isinstance(value, bool):
        return value
    if _is_blank(value):
        return default
    text = str(value).strip().lower()
    if text in {"true", "1", "yes", "y", "active", "ใช้", "ใช่"}:
        return True
    if text in {"false", "0", "no", "n", "inactive", "ไม่ใช้", "ไม่"}:
        return False
    return bool(value)


def _force_to_N(value: float, unit: str) -> float:
    if unit == "kN":
        return kN_to_N(value)
    if unit == "N":
        return float(value)
    if unit == "tonf":
        return tonf_to_N(value)
    raise ValueError(f"Unsupported force unit: {unit}")


def _moment_to_Nmm(value: float, unit: str) -> float:
    if unit == "kN-m":
        return kNm_to_Nmm(value)
    if unit == "N-mm":
        return float(value)
    if unit == "tonf-m":
        return tonfm_to_Nmm(value)
    raise ValueError(f"Unsupported moment unit: {unit}")


def _load_value(row: pd.Series, candidates: list[str]) -> Any:
    for column in candidates:
        if column in row.index and not _is_blank(row.get(column)):
            return row.get(column)
    return None


def _normalize_limit_state(value: Any) -> str | None:
    if _is_blank(value):
        return "ULS"
    text = str(value).strip()
    if text in LOAD_TYPE_OPTIONS:
        return text
    return LOAD_TYPE_ALIASES.get(text.lower())


def _normalize_editor_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Return a paste-friendly editor table with current column names.

    This keeps old session-state tables working after the UI rename from
    ``Combo Name``/``Load Type`` to ``Case Name``/``Limit State``.
    """
    if df is None or df.empty:
        return _default_load_table()

    normalized = df.copy()
    for old_name, new_name in LEGACY_COLUMN_RENAMES.items():
        if old_name in normalized.columns and new_name not in normalized.columns:
            normalized[new_name] = normalized[old_name]

    for column in EDITOR_COLUMNS:
        if column not in normalized.columns:
            normalized[column] = True if column == "Active" else ""

    normalized = normalized[EDITOR_COLUMNS].copy()
    normalized["Active"] = normalized["Active"].map(lambda value: _to_bool(value, default=True)).astype(bool)
    normalized["Case Name"] = normalized["Case Name"].map(lambda value: "" if _is_blank(value) else str(value))
    normalized["Limit State"] = normalized["Limit State"].map(lambda value: _normalize_limit_state(value) or str(value).strip())
    # Pu/Mux/Muy intentionally use TextColumn in st.data_editor so pasted Excel
    # values such as "1,250" or "2500 kN" can be accepted and validated
    # by the parser. Streamlit requires TextColumn to receive string/object dtype,
    # so coerce numeric defaults/session-state values before rendering.
    for numeric_column in ("Pu", "Mux", "Muy"):
        normalized[numeric_column] = normalized[numeric_column].map(lambda value: "" if _is_blank(value) else str(value))
    normalized["Note"] = normalized["Note"].map(lambda value: "" if _is_blank(value) else str(value))
    return normalized


def _load_case_summary(load_cases: list[LoadCase], errors: list[str], total_rows: int) -> LoadCaseSummary:
    active_rows = sum(1 for load_case in load_cases if load_case.active)
    active_uls_rows = sum(1 for load_case in load_cases if load_case.active and load_case.load_type == "ULS")
    active_sls_rows = sum(1 for load_case in load_cases if load_case.active and load_case.load_type == "SLS")
    inactive_rows = sum(1 for load_case in load_cases if not load_case.active)
    excluded_rows = len({error.split(":", 1)[0] for error in errors if error.startswith("Row ")})
    return LoadCaseSummary(
        total_rows=total_rows,
        valid_rows=len(load_cases),
        active_rows=active_rows,
        active_uls_rows=active_uls_rows,
        active_sls_rows=active_sls_rows,
        inactive_rows=inactive_rows,
        excluded_rows=excluded_rows,
    )


def parse_load_cases_from_dataframe(df: pd.DataFrame, force_unit: str, moment_unit: str) -> LoadParseResult:
    errors: list[str] = []
    warnings: list[str] = []
    load_cases: list[LoadCase] = []
    seen_names: set[str] = set()
    nonblank_rows = 0

    for index, row in df.iterrows():
        row_number = int(index) + 1
        if _row_is_blank(row):
            continue
        nonblank_rows += 1

        name_value = _load_value(row, ["Case Name", "Combo Name", "Name"])
        if _is_blank(name_value):
            errors.append(f"Row {row_number}: Case Name cannot be blank.")
            continue
        name = str(name_value).strip()
        name_key = name.lower()
        if name_key in seen_names:
            errors.append(f"Row {row_number}: Duplicate Case Name = {name}.")
            continue
        seen_names.add(name_key)

        numeric_sources = {
            "Pu": ["Pu", "Pu_kN", "Pu_N", "P", "Axial"],
            "Mux": ["Mux", "Mux_kNm", "Mux_Nmm", "Mx", "Mx_kNm", "Mx_Nmm"],
            "Muy": ["Muy", "Muy_kNm", "Muy_Nmm", "My", "My_kNm", "My_Nmm"],
        }
        numeric_values: dict[str, float] = {}
        for column, candidates in numeric_sources.items():
            raw_value = _load_value(row, candidates)
            parsed = _to_float(raw_value)
            if parsed is None:
                errors.append(f"Row {row_number}: {column} must be numeric.")
                numeric_values[column] = 0.0
            else:
                numeric_values[column] = parsed

        limit_state_value = _load_value(row, ["Limit State", "Load Type", "Type"])
        load_type = _normalize_limit_state(limit_state_value)
        if load_type is None:
            errors.append(f"Row {row_number}: Limit State must be one of {', '.join(LOAD_TYPE_OPTIONS)}.")
            load_type = "Other"

        active = _to_bool(row.get("Active"), default=True)
        note_value = _load_value(row, ["Note", "Description", "Remarks"])
        note = None if _is_blank(note_value) else str(note_value)

        if any(error.startswith(f"Row {row_number}:") for error in errors):
            continue

        load_cases.append(
            LoadCase(
                name=name,
                Pu_N=_force_to_N(numeric_values["Pu"], force_unit),
                Mux_Nmm=_moment_to_Nmm(numeric_values["Mux"], moment_unit),
                Muy_Nmm=_moment_to_Nmm(numeric_values["Muy"], moment_unit),
                load_type=load_type,
                active=active,
                note=note,
            )
        )

    active_count = sum(1 for load_case in load_cases if load_case.active)
    active_uls_count = sum(1 for load_case in load_cases if load_case.active and load_case.load_type == "ULS")
    active_sls_count = sum(1 for load_case in load_cases if load_case.active and load_case.load_type == "SLS")
    if load_cases and active_count == 0:
        warnings.append("No active load case is selected.")
    if load_cases and active_uls_count == 0:
        warnings.append("No active ULS load case is available for PMM strength demand/capacity checks.")

    info = [
        f"{active_count} active load case(s).",
        f"{active_uls_count} active ULS case(s) used by strength checks; {active_sls_count} active SLS case(s) stored for service checks.",
    ]
    if errors:
        info.append("Rows with validation errors are excluded from analysis until corrected.")
    if nonblank_rows == 0:
        info.append("No non-blank load rows found.")
    return LoadParseResult(load_cases=load_cases, errors=errors, warnings=warnings, info=info)


def load_cases_from_dataframe(df: pd.DataFrame, force_unit: str, moment_unit: str) -> list[LoadCase]:
    result = parse_load_cases_from_dataframe(df, force_unit, moment_unit)
    if result.errors:
        raise ValueError("\n".join(result.errors))
    return result.load_cases


def _preview_dataframe(load_cases: list[LoadCase]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Case Name": load_case.name,
                "Pu_N": load_case.Pu_N,
                "Mux_Nmm": load_case.Mux_Nmm,
                "Muy_Nmm": load_case.Muy_Nmm,
                "Limit State": load_case.load_type,
                "Active": load_case.active,
            }
            for load_case in load_cases
        ]
    )


def _valid_load_cases_dataframe(load_cases: list[LoadCase], force_unit: str, moment_unit: str) -> pd.DataFrame:
    def from_internal_force(value_n: float) -> float:
        if force_unit == "kN":
            return value_n / 1000.0
        if force_unit == "N":
            return value_n
        if force_unit == "tonf":
            return value_n / 9806.65
        return value_n

    def from_internal_moment(value_nmm: float) -> float:
        if moment_unit == "kN-m":
            return value_nmm / 1_000_000.0
        if moment_unit == "N-mm":
            return value_nmm
        if moment_unit == "tonf-m":
            return value_nmm / 9_806_650.0
        return value_nmm

    return pd.DataFrame(
        [
            {
                "Active": load_case.active,
                "Case Name": load_case.name,
                "Limit State": load_case.load_type,
                f"Pu ({force_unit})": from_internal_force(load_case.Pu_N),
                f"Mux ({moment_unit})": from_internal_moment(load_case.Mux_Nmm),
                f"Muy ({moment_unit})": from_internal_moment(load_case.Muy_Nmm),
                "Note": load_case.note or "",
            }
            for load_case in load_cases
        ]
    )


def _render_summary_metrics(result: LoadParseResult, total_rows: int) -> None:
    summary = _load_case_summary(result.load_cases, result.errors, total_rows)
    cols = st.columns(5)
    cols[0].metric("Valid cases", summary.valid_rows, help="Valid load cases after validation.")
    cols[1].metric("Active ULS", summary.active_uls_rows, help="Active ULS cases used by PMM strength demand/capacity checks.")
    cols[2].metric("Active SLS", summary.active_sls_rows, help="Active SLS cases stored for serviceability checks.")
    cols[3].metric("Inactive", summary.inactive_rows, help="Valid rows with Active unchecked.")
    cols[4].metric("Excluded", summary.excluded_rows, help="Non-blank rows excluded due to validation errors.")


def _render_validation_panel(result: LoadParseResult) -> None:
    st.subheader("Load Validation")
    st.caption("Only valid active load cases are used by analysis. Invalid or inactive rows are excluded.")
    if result.errors:
        with st.expander("Rows Excluded from Analysis", expanded=True):
            for error in result.errors:
                st.error(error)
    else:
        st.success("No validation errors")

    if result.warnings:
        for warning in result.warnings:
            st.warning(warning)

    for info in result.info:
        st.info(info)


def _render_load_template_downloads() -> None:
    st.markdown("**Recommended workflow: Download template → fill in Excel → upload → preview → apply**")
    st.caption(
        "Use this workflow for reliable load import from Excel, CSiBridge, ETABS, or post-processing spreadsheets. "
        "The table editor below remains available for final manual edits."
    )
    template = _excel_template_dataframe()
    st.dataframe(template, use_container_width=True, hide_index=True)

    cols = st.columns(2)
    with cols[0]:
        st.download_button(
            "Download Excel load template",
            data=_excel_template_bytes(),
            file_name="concrete_pmm_load_template.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key="ui_keys1_loads_page_download_button_1534",
        )
    with cols[1]:
        st.download_button(
            "Download CSV load template",
            data=template.to_csv(index=False).encode("utf-8"),
            file_name="concrete_pmm_load_template.csv",
            mime="text/csv",
            use_container_width=True,
            key="ui_keys1_loads_page_download_button_1542",
        )


def _render_load_import_workflow(force_unit: str, moment_unit: str) -> None:
    st.markdown("**Import Load Cases from Excel / CSV**")
    st.caption(
        "Upload a completed template or compatible load table, preview validation, then apply it to the editable load table. "
        "Applying replaces the current load table so accidental partial paste errors are avoided."
    )
    uploaded_file = st.file_uploader(
        "Upload completed load template",
        type=IMPORT_FILE_TYPES,
        help="Supported files: .xlsx or .csv. The first sheet is read for Excel files.",
        key="loads_import_file",
    )
    if uploaded_file is None:
        return

    try:
        imported_raw = _read_uploaded_load_table(uploaded_file)
        imported_editor = prepare_imported_load_table(imported_raw)
    except Exception as exc:  # pragma: no cover - UI guardrail
        st.error(f"Could not read load import file: {exc}")
        return

    if imported_editor.empty:
        st.warning("The uploaded file does not contain any non-blank load rows.")
        return

    result = parse_load_cases_from_dataframe(imported_editor, force_unit, moment_unit)
    st.markdown("**Import Preview**")
    st.caption("Preview of rows that will be applied to the Load Case Input Table after normalization.")
    st.dataframe(imported_editor, use_container_width=True, hide_index=True)
    _render_summary_metrics(result, total_rows=len(imported_editor))

    if result.errors:
        with st.expander("Import Rows Excluded from Analysis", expanded=True):
            for error in result.errors:
                st.error(error)
        st.warning("Fix the highlighted import errors before applying this file to the load table.")
        apply_disabled = True
    else:
        st.success("Import validation passed. You can apply these rows to the load table.")
        apply_disabled = False

    if st.button("Apply imported loads to table", type="primary", use_container_width=True, disabled=apply_disabled, key="ui_keys1_loads_page_button_1593"):
        st.session_state["loads_table"] = imported_editor.copy()
        st.session_state.pop("loads_data_editor", None)
        st.success("Imported load cases applied to the editable load table.")
        st.rerun()


def _render_workflow_import_tools(
    *,
    title: str,
    table_name: str,
    columns: list[str],
    numeric_columns: list[str],
    state_key: str,
    editor_key: str,
    key_prefix: str,
    default_values: dict[str, Any] | None = None,
    unique_key_columns: list[str] | None = None,
    stage_label: str | None = None,
    replace_callback: Any | None = None,
    append_callback: Any | None = None,
    template_df: pd.DataFrame | None = None,
    csi_girder: bool = False,
    import_force_unit: str = 'kN',
    import_moment_unit: str = 'kN-m',
) -> None:
    """Render download/import/apply controls for workflow-specific load inputs."""

    if csi_girder:
        from concrete_pmm_pro.ui.girder_csi_import import render_import
        render_import(state_key=state_key, editor_key=editor_key, key_prefix=key_prefix,
            force_unit=import_force_unit, moment_unit=import_moment_unit)
        return
    template = _stringify_table(template_df, columns) if template_df is not None else _sample_workflow_template(table_name, columns, stage_label=stage_label)
    st.markdown(f"**{title}**")
    st.caption("Download the template, fill it in Excel, upload it, validate, then replace or append rows.")
    st.dataframe(template, use_container_width=True, hide_index=True)
    dl_cols = st.columns(2)
    with dl_cols[0]:
        st.download_button(
            "Download Excel template",
            data=_workflow_template_bytes(
                template,
                sheet_name=table_name,
                instructions=_workflow_template_instructions(columns),
            ),
            file_name=f"{key_prefix}_template.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key=f"{key_prefix}_xlsx_template_download",
        )
    with dl_cols[1]:
        st.download_button(
            "Download CSV template",
            data=template.to_csv(index=False).encode("utf-8"),
            file_name=f"{key_prefix}_template.csv",
            mime="text/csv",
            use_container_width=True,
            key=f"{key_prefix}_csv_template_download",
        )

    uploaded_file = st.file_uploader(
        f"Upload {title}",
        type=IMPORT_FILE_TYPES,
        help="Supported files: .xlsx or .csv. The first sheet is read for Excel files.",
        key=f"{key_prefix}_import_file",
    )
    if uploaded_file is None:
        return
    try:
        imported_raw = _read_uploaded_load_table(uploaded_file)
        imported = prepare_imported_workflow_load_table(imported_raw, columns, default_values=default_values)
    except Exception as exc:  # pragma: no cover - UI guardrail
        st.error(f"Could not read load import file: {exc}")
        return
    if imported.empty:
        st.warning("The uploaded file does not contain any non-blank load rows.")
        return
    result = _workflow_table_result(
        imported,
        table_name=table_name,
        numeric_columns=numeric_columns,
        unique_key_columns=unique_key_columns,
    )
    st.markdown("**Import Preview**")
    st.dataframe(imported, use_container_width=True, hide_index=True)
    if result.errors or not any(load.active for load in result.load_cases):
        with st.expander("Import validation errors", expanded=True):
            for error in result.errors:
                st.error(error)
            if not any(load.active for load in result.load_cases):
                st.error("No active, recognized load rows. Use the matching import format; existing loads are unchanged.")
        apply_disabled = True
    else:
        st.success("Import validation passed.")
        apply_disabled = False
    for warning in result.warnings:
        st.warning(warning)
    for info in result.info:
        st.info(info)

    action_cols = st.columns(2)
    with action_cols[0]:
        if st.button("Replace current rows", type="primary", use_container_width=True, disabled=apply_disabled, key=f"{key_prefix}_replace_import"):
            if replace_callback is not None:
                replace_callback(imported)
            else:
                st.session_state[state_key] = imported
            st.session_state.pop(editor_key, None)
            _sync_workflow_load_tables_metadata()
            st.success("Imported rows replaced the current table.")
            st.rerun()
    with action_cols[1]:
        if st.button("Append imported rows", use_container_width=True, disabled=apply_disabled, key=f"{key_prefix}_append_import"):
            if append_callback is not None:
                append_callback(imported)
            else:
                current = _stringify_table(pd.DataFrame(st.session_state.get(state_key)), columns)
                st.session_state[state_key] = _stringify_table(pd.concat([current, imported], ignore_index=True), columns)
            st.session_state.pop(editor_key, None)
            _sync_workflow_load_tables_metadata()
            st.success("Imported rows appended to the current table.")
            st.rerun()


def _render_column_load_tables(force_unit: str, moment_unit: str) -> None:
    st.markdown("### Column / Pier / Wall / Pylon Loads")
    st.caption(
        "ULS and SLS loads are separated so PMM strength, shear demand, and service stress resultants are not mixed. "
        "Only Pu/Mux/Muy from active ULS rows are passed to the existing PMM demand/capacity workflow."
    )

    with st.expander("Excel / CSV load template", expanded=False):
        st.caption("The current import template maps to the Column/Pier PMM workflow and will be split into ULS/SLS tables.")
        _render_load_template_downloads()

    with st.expander("Import Column/Pier Load Cases from Excel / CSV", expanded=False):
        st.caption("Imported Pu/Mux/Muy rows are split by Limit State into the workflow-specific ULS and SLS tables.")
        uploaded_file = st.file_uploader(
            "Upload completed Column/Pier load template",
            type=IMPORT_FILE_TYPES,
            help="Supported files: .xlsx or .csv. The first sheet is read for Excel files.",
            key="column_loads_import_file",
        )
        if uploaded_file is not None:
            try:
                imported_raw = _read_uploaded_load_table(uploaded_file)
                imported_editor = prepare_imported_load_table(imported_raw)
                imported_uls, imported_sls = _split_mixed_editor_table_to_column_tables(imported_editor)
            except Exception as exc:  # pragma: no cover - UI guardrail
                st.error(f"Could not read load import file: {exc}")
            else:
                result = parse_load_cases_from_dataframe(imported_editor, force_unit, moment_unit)
                st.dataframe(imported_editor, use_container_width=True, hide_index=True)
                _render_summary_metrics(result, total_rows=len(imported_editor))
                if result.errors:
                    st.warning("Fix import validation errors before applying this file.")
                    with st.expander("Import Rows Excluded from Analysis", expanded=True):
                        for error in result.errors:
                            st.error(error)
                elif st.button("Apply imported loads to Column/Pier ULS/SLS tables", type="primary", use_container_width=True, key="ui_keys1_loads_page_button_1743"):
                    st.session_state["column_uls_loads_table"] = imported_uls
                    st.session_state["column_sls_loads_table"] = imported_sls
                    st.session_state.pop("column_uls_loads_editor", None)
                    st.session_state.pop("column_sls_loads_editor", None)
                    st.success("Imported loads applied to workflow-specific Column/Pier tables.")
                    st.rerun()

    st.markdown("#### ULS PMM / Shear Loads")
    st.caption(
        "Use factored loads. PMM checks use Pu, Mux, and Muy. Vux, Vuy, and Tu are stored for future shear/torsion design."
    )
    uls_df = _stringify_table(pd.DataFrame(st.session_state.get("column_uls_loads_table")), COLUMN_ULS_LOAD_COLUMNS)
    edited_uls = batch_data_editor(
        uls_df,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        column_config={
            "Active": st.column_config.CheckboxColumn("Active"),
            "Case Name": st.column_config.TextColumn("Case Name"),
            "Pu": st.column_config.TextColumn(f"Pu ({force_unit}, compression +)", help="Factored axial force for PMM. Compression is positive."),
            "Mux": st.column_config.TextColumn(f"Mux ({moment_unit})", help="Factored moment about x-axis for PMM."),
            "Muy": st.column_config.TextColumn(f"Muy ({moment_unit})", help="Factored moment about y-axis for PMM."),
            "Vux": st.column_config.TextColumn(f"Vux ({force_unit})", help="Factored shear in x-direction for future shear design."),
            "Vuy": st.column_config.TextColumn(f"Vuy ({force_unit})", help="Factored shear in y-direction for future shear design."),
            "Tu": st.column_config.TextColumn(f"Tu ({moment_unit})", help="Factored torsion about member longitudinal axis. Future design use."),
            "Note": st.column_config.TextColumn("Note"),
        },
        key="column_uls_loads_editor",
        on_change=_sync_simple_load_editor_to_table,
        args=("column_uls_loads_table", "column_uls_loads_editor", COLUMN_ULS_LOAD_COLUMNS),
        ui=st,
    )
    edited_uls = _stringify_table(edited_uls, COLUMN_ULS_LOAD_COLUMNS)
    _store_editor_table_and_rerun_on_change(
        "column_uls_loads_table",
        edited_uls,
        uls_df,
        COLUMN_ULS_LOAD_COLUMNS,
    )

    with st.expander("Import Column/Pier SLS Loads from Excel / CSV", expanded=False):
        st.caption("Column/Pier SLS loads follow the same case-based import pattern as the accepted ULS table; no station column is used.")
        _render_workflow_import_tools(
            title="Column/Pier SLS load import",
            table_name="Column/Pier SLS",
            columns=COLUMN_SLS_LOAD_COLUMNS,
            numeric_columns=["P", "Mx", "My"],
            state_key="column_sls_loads_table",
            editor_key="column_sls_loads_editor",
            key_prefix="column_sls_loads",
            unique_key_columns=["Case Name"],
        )

    st.markdown("#### SLS Stress Loads")
    st.caption("Use service-level resultants for elastic SLS stress checks. Do not enter live load separately if this SLS case already includes it.")
    sls_df = _stringify_table(pd.DataFrame(st.session_state.get("column_sls_loads_table")), COLUMN_SLS_LOAD_COLUMNS)
    edited_sls = batch_data_editor(
        sls_df,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        column_config={
            "Active": st.column_config.CheckboxColumn("Active"),
            "Case Name": st.column_config.TextColumn("Case Name"),
            "P": st.column_config.TextColumn(f"P ({force_unit}, compression +)", help="Service axial force. Compression is positive."),
            "Mx": st.column_config.TextColumn(f"Mx ({moment_unit})", help="Service moment about x-axis."),
            "My": st.column_config.TextColumn(f"My ({moment_unit})", help="Service moment about y-axis."),
            "Note": st.column_config.TextColumn("Note"),
        },
        key="column_sls_loads_editor",
        on_change=_sync_simple_load_editor_to_table,
        args=("column_sls_loads_table", "column_sls_loads_editor", COLUMN_SLS_LOAD_COLUMNS),
        ui=st,
    )
    edited_sls = _stringify_table(edited_sls, COLUMN_SLS_LOAD_COLUMNS)
    _store_editor_table_and_rerun_on_change(
        "column_sls_loads_table",
        edited_sls,
        sls_df,
        COLUMN_SLS_LOAD_COLUMNS,
    )

    legacy_editor = _column_workflow_tables_to_legacy_editor_table(edited_uls, edited_sls)
    st.session_state["loads_table"] = legacy_editor
    result = parse_load_cases_from_dataframe(legacy_editor, force_unit, moment_unit)
    st.session_state["load_cases"] = result.load_cases
    _sync_workflow_load_tables_metadata()

    nonblank_count = sum(0 if _row_is_blank(row) else 1 for _, row in legacy_editor.iterrows())
    _render_summary_metrics(result, total_rows=nonblank_count)
    _render_validation_panel(result)

    with st.expander("Valid Column/Pier Load Cases Used by Analysis", expanded=True):
        st.caption("Existing PMM/SLS analysis still receives valid active rows converted to Pu/Mux/Muy internal resultants.")
        st.dataframe(_valid_load_cases_dataframe(result.load_cases, force_unit, moment_unit), use_container_width=True, hide_index=True)

    with st.expander("Internal Units Preview", expanded=False):
        st.caption("Internal solver units are N and N-mm. Shear/torsion columns are stored for future design but not passed to PMM yet.")
        st.dataframe(_preview_dataframe(st.session_state["load_cases"]), use_container_width=True, hide_index=True)




def _active_topping_thickness_mm_from_session() -> float:
    params = st.session_state.get("section_parameters") or {}
    if isinstance(params, dict):
        try:
            return max(float(params.get("Tslab_mm", 0.0) or 0.0), 0.0)
        except (TypeError, ValueError):
            return 0.0
    return 0.0


def _active_precast_area_mm2_from_session() -> float:
    geometry = st.session_state.get("section_geometry")
    if isinstance(geometry, dict):
        try:
            geometry = SectionGeometry.model_validate(geometry)
        except Exception:
            geometry = None
    if not isinstance(geometry, SectionGeometry):
        return 0.0
    try:
        return max(float(summarize_geometry(geometry).area_mm2), 0.0)
    except Exception:
        return 0.0


def _ensure_beam_girder_construction_uls_settings() -> dict[str, Any]:
    existing = st.session_state.get(BEAM_GIRDER_CONSTRUCTION_ULS_SETTINGS_KEY)
    if not isinstance(existing, dict):
        existing = {}
    normalized = construction_uls_settings_from_mapping(existing).as_metadata()
    st.session_state[BEAM_GIRDER_CONSTRUCTION_ULS_SETTINGS_KEY] = normalized
    return normalized


def _render_bridge_precast_construction_uls_inputs() -> None:
    """Render source-of-truth construction-stage ULS settings for composite girders."""

    if not _active_is_precast_i_girder():
        return
    system = system_settings_from_mapping(st.session_state.get(BEAM_GIRDER_SYSTEM_SETTINGS_KEY))
    raw = _ensure_beam_girder_construction_uls_settings()
    settings = construction_uls_settings_from_mapping(raw)
    area_mm2 = _active_precast_area_mm2_from_session()
    deck_t_mm = _active_topping_thickness_mm_from_session()

    with st.container(border=True):
        st.markdown("#### Construction ULS — Auto Demand · Noncomposite")
        st.caption(
            "For Precast Composite Girder only. The app generates the construction-stage simple-span demand from the precast girder self-weight, wet CIP deck, and engineer-entered temporary loads. "
            "The resisting section at this stage is the precast girder only. Final Composite ULS demand remains the imported FEA strength-resultant table below."
        )
        cols = st.columns(4)
        with cols[0]:
            raw["construction_support"] = st.selectbox(
                "Construction support",
                ["Unshored", "Shored"],
                index=0 if settings.is_unshored else 1,
                key="beam_girder_construction_uls_support",
                help="Automatic noncomposite girder demand is implemented for ordinary unshored construction. Shored construction requires a separate construction model and is blocked from automatic acceptance.",
            )
        with cols[1]:
            raw["include_girder_self_weight"] = st.checkbox(
                "Include girder self-weight",
                value=settings.include_girder_self_weight,
                key="beam_girder_construction_uls_include_sw",
            )
        with cols[2]:
            raw["include_wet_deck"] = st.checkbox(
                "Include wet CIP deck",
                value=settings.include_wet_deck,
                key="beam_girder_construction_uls_include_wet_deck",
            )
        with cols[3]:
            st.metric("Deck thickness", f"{deck_t_mm:.1f} mm")

        load_cols = st.columns(2)
        with load_cols[0]:
            raw["include_formwork"] = st.checkbox(
                "Include formwork / SIP forms",
                value=settings.include_formwork,
                key="beam_girder_construction_uls_include_formwork",
            )
            raw["formwork_line_load_kN_m"] = st.number_input(
                "Formwork / SIP forms (kN/m per girder)",
                min_value=0.0, step=0.25, value=float(settings.formwork_line_load_kN_m), format="%.3f",
                key="beam_girder_construction_uls_formwork_load",
            )
        with load_cols[1]:
            raw["include_construction_live_load"] = st.checkbox(
                "Include construction live load",
                value=settings.include_construction_live_load,
                key="beam_girder_construction_uls_include_live",
            )
            raw["construction_live_load_kN_m"] = st.number_input(
                "Construction live load (kN/m per girder)",
                min_value=0.0, step=0.25, value=float(settings.construction_live_load_kN_m), format="%.3f",
                key="beam_girder_construction_uls_live_load",
            )

        with st.expander("Construction ULS factors — engineer confirmation required", expanded=True):
            st.warning(
                "Concrete Section Pro does not silently select AASHTO construction load factors in this milestone. Enter the project-applicable factors and confirm their basis before Construction ULS can issue PASS/FAIL."
            )
            fcols = st.columns(4)
            with fcols[0]:
                raw["gamma_girder_self_weight"] = st.number_input("γ · girder self-weight", min_value=0.01, step=0.05, value=float(settings.gamma_girder_self_weight), format="%.3f", key="beam_girder_construction_uls_gamma_sw")
            with fcols[1]:
                raw["gamma_wet_deck"] = st.number_input("γ · wet deck", min_value=0.01, step=0.05, value=float(settings.gamma_wet_deck), format="%.3f", key="beam_girder_construction_uls_gamma_wet")
            with fcols[2]:
                raw["gamma_formwork"] = st.number_input("γ · formwork", min_value=0.01, step=0.05, value=float(settings.gamma_formwork), format="%.3f", key="beam_girder_construction_uls_gamma_form")
            with fcols[3]:
                raw["gamma_construction_live"] = st.number_input("γ · construction live", min_value=0.01, step=0.05, value=float(settings.gamma_construction_live), format="%.3f", key="beam_girder_construction_uls_gamma_live")
            raw["factor_basis"] = st.text_input(
                "Factor basis / project note",
                value=str(settings.factor_basis),
                key="beam_girder_construction_uls_factor_basis",
                help="Record the applicable project/AASHTO/contract construction-stage load-factor basis here.",
            )
            raw["factors_confirmed"] = st.checkbox(
                "I have verified these Construction ULS factors for the project",
                value=settings.factors_confirmed,
                key="beam_girder_construction_uls_factors_confirmed",
            )

        normalized = construction_uls_settings_from_mapping(raw)
        st.session_state[BEAM_GIRDER_CONSTRUCTION_ULS_SETTINGS_KEY] = normalized.as_metadata()
        demand = build_construction_uls_demand(
            system=system,
            settings=normalized,
            precast_area_mm2=area_mm2,
            deck_thickness_mm=deck_t_mm,
        )
        st.dataframe(pd.DataFrame(demand.component_rows()), use_container_width=True, hide_index=True)
        status = demand.status
        _render_load_compact_cards(
            [
                {"title": "Construction route", "value": normalized.construction_support.upper(), "detail": "precast girder only", "status": "info" if normalized.is_unshored else "warning"},
                {"title": "Unfactored total", "value": f"{demand.unfactored_total_kN_m:.3f} kN/m", "detail": "auto + user temporary loads", "status": "info"},
                {"title": "Factored total", "value": f"{demand.factored_total_kN_m:.3f} kN/m", "detail": "using entered factors", "status": "info"},
                {"title": "ULS factor gate", "value": status, "detail": "confirmed" if demand.factors_ready else "engineer confirmation required", "status": "ready" if status == "READY" else ("danger" if status == "BLOCKED" else "warning")},
            ],
            columns=4,
        )
        for warning in demand.warnings:
            st.warning(warning)


def _ensure_beam_girder_sls_auto_load_settings() -> dict[str, Any]:
    existing = st.session_state.get(BEAM_GIRDER_SLS_AUTO_LOAD_SETTINGS_KEY)
    if not isinstance(existing, dict):
        existing = {}
    normalized = auto_load_settings_from_mapping(existing).as_metadata()
    st.session_state[BEAM_GIRDER_SLS_AUTO_LOAD_SETTINGS_KEY] = normalized
    return normalized


def _ensure_building_service_load_settings() -> dict[str, Any]:
    existing = st.session_state.get(BUILDING_BEAM_GIRDER_SERVICE_LOAD_SETTINGS_KEY)
    if not isinstance(existing, dict):
        existing = {}
    normalized = building_service_load_settings_from_mapping(existing).as_metadata()
    st.session_state[BUILDING_BEAM_GIRDER_SERVICE_LOAD_SETTINGS_KEY] = normalized
    return normalized


def _render_building_beam_girder_service_load_inputs() -> None:
    """Render Building Beam/Girder ACI service load inputs.

    BUILDING.SLS1A intentionally avoids bridge-only SDL components.  It
    generates simple-span service UDL moments from building SDL/LL inputs only;
    Transfer/Construction auto stresses and Analysis diagram connection remain
    staged follow-up work.
    """

    system = system_settings_from_mapping(st.session_state.get(BEAM_GIRDER_SYSTEM_SETTINGS_KEY))
    settings_data = _ensure_building_service_load_settings()
    settings = building_service_load_settings_from_mapping(settings_data)
    with st.container(border=True):
        st.markdown("#### Building Beam/Girder ACI Service Load Components")
        st.caption(
            "Use building-style area loads. The app converts q (kN/m²) × tributary width into simple-span line load and service bending moment. "
            "Topping/slab data is taken from Section/Composite metadata; do not re-enter topping here."
        )
        _render_load_compact_cards(
            [
                {"title": "Span L", "value": f"{system.span_length_m:.3f} m", "detail": "from Section Builder", "status": "info"},
                {"title": "Beam/Girder spacing", "value": f"{system.girder_spacing_m:.3f} m", "detail": "building spacing", "status": "info"},
                {"title": "Tributary width", "value": f"{system.effective_tributary_width_m:.3f} m", "detail": "load take-down width", "status": "info"},
                {"title": "Code basis", "value": "ACI 318", "detail": "building SLS context", "status": "info"},
                {"title": "Bridge SDL", "value": "Not used", "detail": "hidden bridge components", "status": "neutral"},
            ],
            columns=5,
        )
        st.caption("Spacing and tributary width come from Sections → Section Builder → Building Member Assembly. Change them in Section Builder, not in this Loads panel.")

        stage_cols = st.columns(3)
        with stage_cols[0]:
            st.markdown("**Transfer**")
            st.info("Auto basis: precast girder self-weight + Pe at transfer. No SLS load table is required by default.")
        with stage_cols[1]:
            st.markdown("**Construction**")
            st.info(
                f"Auto basis: girder self-weight + wet topping/slab + Pe at construction. Current Tslab = {_active_topping_thickness_mm_from_session():.1f} mm."
            )
        with stage_cols[2]:
            st.markdown("**Service**")
            st.info("Input Building SDL and LL below. The app generates simple-span service moments; prestress final Pe is handled in Analysis.")

        left, right = st.columns(2)
        with left:
            settings_data["include_service_sdl"] = st.checkbox(
                "Include SDL",
                value=bool(settings.include_service_sdl),
                key="building_sls_include_service_sdl",
            )
            settings_data["service_sdl_kN_m2"] = st.number_input(
                "🟨 SDL (kN/m²)",
                min_value=0.0,
                step=0.25,
                value=float(settings.service_sdl_kN_m2),
                format="%.3f",
                key="building_sls_service_sdl_kN_m2",
                help="Building superimposed dead load such as finishes, ceiling/MEP, partition allowance, or other permanent area load.",
            )
            settings_data["include_additional_sdl"] = st.checkbox(
                "Include additional SDL",
                value=bool(settings.include_additional_sdl),
                key="building_sls_include_additional_sdl",
            )
            mode_options = ["Area load kN/m²", "Direct kN/m"]
            mode_value = settings.additional_sdl_mode if settings.additional_sdl_mode in mode_options else mode_options[0]
            settings_data["additional_sdl_mode"] = st.selectbox(
                "Additional SDL input mode",
                mode_options,
                index=mode_options.index(mode_value),
                key="building_sls_additional_sdl_mode",
            )
            settings_data["additional_sdl_kN_m2"] = st.number_input(
                "Additional SDL area load (kN/m²)",
                min_value=0.0,
                step=0.25,
                value=float(settings.additional_sdl_kN_m2),
                format="%.3f",
                key="building_sls_additional_sdl_kN_m2",
            )
            settings_data["additional_sdl_line_load_kN_m"] = st.number_input(
                "Additional SDL line load (kN/m)",
                min_value=0.0,
                step=0.25,
                value=float(settings.additional_sdl_line_load_kN_m),
                format="%.3f",
                key="building_sls_additional_sdl_line_load_kN_m",
            )
        with right:
            settings_data["include_service_ll"] = st.checkbox(
                "Include LL",
                value=bool(settings.include_service_ll),
                key="building_sls_include_service_ll",
            )
            settings_data["service_ll_kN_m2"] = st.number_input(
                "🟨 LL (kN/m²)",
                min_value=0.0,
                step=0.25,
                value=float(settings.service_ll_kN_m2),
                format="%.3f",
                key="building_sls_service_ll_kN_m2",
                help="Building live load for service stress preview. Use project-specific service combination factors outside this field where required.",
            )
            st.warning(
                "Do not enter bridge barrier/parapet/sidewalk, wearing surface, or CSiBridge bridge LL+IM here. "
                "This Building workflow uses ACI 318 context and building-style SDL/LL loads."
            )

        normalized = building_service_load_settings_from_mapping(settings_data)
        st.session_state[BUILDING_BEAM_GIRDER_SERVICE_LOAD_SETTINGS_KEY] = normalized.as_metadata()
        components = building_service_load_components_kN_m(system, normalized)
        summary = pd.DataFrame(
            [
                {
                    "Component": label,
                    "Basis": "q × tributary width" if "LL" in label or label == "Building SDL" else normalized.additional_sdl_mode,
                    "w (kN/m)": value,
                    "Mmax = wL²/8 (kN-m)": value * system.span_length_m**2 / 8.0,
                }
                for label, value in components
            ]
            or [{"Component": "No active building service load", "Basis": "Input SDL/LL above", "w (kN/m)": 0.0, "Mmax = wL²/8 (kN-m)": 0.0}]
        )
        st.dataframe(summary, use_container_width=True, hide_index=True)
        total_w = building_service_total_load_kN_m(system, normalized)
        st.caption(
            f"Total Building service UDL = {total_w:.3f} kN/m. Simple-span M(x)=w·x·(L-x)/2 and Mmax={total_w * system.span_length_m**2 / 8.0:.3f} kN-m."
        )
        with st.expander("Generated service moment preview", expanded=False):
            st.dataframe(pd.DataFrame(building_service_moment_rows(system, normalized)), use_container_width=True, hide_index=True)


def _render_beam_girder_auto_sls_load_component_inputs() -> None:
    """Render practical SLS auto-load component settings for Beam/Girder workflows."""

    system = system_settings_from_mapping(st.session_state.get(BEAM_GIRDER_SYSTEM_SETTINGS_KEY))
    settings_data = _ensure_beam_girder_sls_auto_load_settings()
    settings = auto_load_settings_from_mapping(settings_data)
    with st.container(border=True):
        st.markdown("#### Beam/Girder SLS Auto Load Components")
        st.caption(
            "Practical simple-span auto-load inputs for SLS stress diagrams. Transfer and Construction can use auto dead-load components; "
            "Service SDL after composite can be calculated here while LL+IM remains a user/imported action from CSiBridge."
        )
        _render_load_compact_cards(
            [
                {"title": "Span L", "value": f"{system.span_length_m:.3f} m", "detail": "from Section Builder", "status": "info"},
                {"title": "Girder spacing", "value": f"{system.girder_spacing_m:.3f} m", "detail": "assembly spacing", "status": "info"},
                {"title": "Number of girders", "value": f"{system.number_of_girders:d}", "detail": "assembly count", "status": "info"},
                {"title": "Tributary width", "value": f"{system.effective_tributary_width_m:.3f} m", "detail": "load take-down width", "status": "info"},
            ],
            columns=4,
        )
        st.caption("These values come from Sections → Section Builder → Bridge Section Assembly. Change them there, not inside this load-component panel.")

        stage_cols = st.columns(3)
        with stage_cols[0]:
            st.markdown("**Transfer**")
            settings_data["include_transfer_girder_self_weight"] = st.checkbox(
                "Include auto girder self-weight",
                value=bool(settings.include_transfer_girder_self_weight),
                key="beam_sls_auto_include_transfer_self_weight",
                help="Uses gross precast section area and concrete unit weight from Setup. Pe_transfer is still added separately in Analysis.",
            )
        with stage_cols[1]:
            st.markdown("**Construction**")
            settings_data["include_construction_girder_self_weight"] = st.checkbox(
                "Include girder self-weight",
                value=bool(settings.include_construction_girder_self_weight),
                key="beam_sls_auto_include_construction_self_weight",
            )
            settings_data["include_construction_wet_topping"] = st.checkbox(
                "Include wet deck/topping",
                value=bool(settings.include_construction_wet_topping),
                key="beam_sls_auto_include_construction_topping",
                help="Uses Tslab from Section Builder and tributary width from Setup. Section basis remains pre-composite/precast gross.",
            )
            st.caption(f"Current Tslab from Section Builder: {_active_topping_thickness_mm_from_session():.1f} mm")
        with stage_cols[2]:
            st.markdown("**Service**")
            st.caption("Auto SDL after composite only. Import/enter LL+IM separately; do not import total service combo unless auto components are disabled.")

        with st.expander("Service SDL after composite inputs", expanded=True):
            left, right = st.columns(2)
            with left:
                settings_data["include_service_barrier_sidewalk"] = st.checkbox(
                    "Include Barrier / Parapet / Sidewalk",
                    value=bool(settings.include_service_barrier_sidewalk),
                    key="beam_sls_auto_include_barrier_sidewalk",
                )
                settings_data["barrier_sidewalk_total_area_both_sides_m2"] = st.number_input(
                    "🟨 Barrier / Parapet / Sidewalk total area for both sides (m²)",
                    min_value=0.0,
                    step=0.05,
                    value=float(settings.barrier_sidewalk_total_area_both_sides_m2),
                    format="%.3f",
                    key="beam_sls_auto_barrier_total_area_both_sides_m2",
                    help="Default 1.50 m² is the combined area for both sides; each side is 0.75 m².",
                )
                settings_data["barrier_sidewalk_unit_weight_kN_m3"] = st.number_input(
                    "Barrier / Parapet / Sidewalk unit weight (kN/m³)",
                    min_value=0.0,
                    step=0.5,
                    value=float(settings.barrier_sidewalk_unit_weight_kN_m3),
                    format="%.2f",
                    key="beam_sls_auto_barrier_unit_weight",
                )
                settings_data["include_service_wearing_surface"] = st.checkbox(
                    "Include wearing surface",
                    value=bool(settings.include_service_wearing_surface),
                    key="beam_sls_auto_include_wearing",
                )
                settings_data["wearing_thickness_mm"] = st.number_input(
                    "🟨 Wearing surface thickness (mm)",
                    min_value=0.0,
                    step=5.0,
                    value=float(settings.wearing_thickness_mm),
                    format="%.1f",
                    key="beam_sls_auto_wearing_thickness_mm",
                    help="Default 80 mm.",
                )
                settings_data["wearing_unit_weight_kN_m3"] = st.number_input(
                    "Wearing surface unit weight (kN/m³)",
                    min_value=0.0,
                    step=0.5,
                    value=float(settings.wearing_unit_weight_kN_m3),
                    format="%.2f",
                    key="beam_sls_auto_wearing_unit_weight",
                    help="Default 24 kN/m³ unless overridden.",
                )
            with right:
                settings_data["include_service_other_sdl"] = st.checkbox(
                    "Include Other SDL",
                    value=bool(settings.include_service_other_sdl),
                    key="beam_sls_auto_include_other_sdl",
                )
                mode_options = ["Area load kN/m²", "Direct kN/m per girder"]
                mode_value = settings.other_sdl_mode if settings.other_sdl_mode in mode_options else mode_options[0]
                settings_data["other_sdl_mode"] = st.selectbox(
                    "Other SDL input mode",
                    mode_options,
                    index=mode_options.index(mode_value),
                    key="beam_sls_auto_other_sdl_mode",
                    help="Area load is multiplied by tributary width. Direct line load is already per girder.",
                )
                settings_data["other_sdl_area_load_kN_m2"] = st.number_input(
                    "Other SDL area load (kN/m²)",
                    min_value=0.0,
                    step=0.25,
                    value=float(settings.other_sdl_area_load_kN_m2),
                    format="%.3f",
                    key="beam_sls_auto_other_sdl_area_load",
                )
                settings_data["other_sdl_line_load_kN_m_per_girder"] = st.number_input(
                    "Other SDL direct line load (kN/m per girder)",
                    min_value=0.0,
                    step=0.25,
                    value=float(settings.other_sdl_line_load_kN_m_per_girder),
                    format="%.3f",
                    key="beam_sls_auto_other_sdl_line_load",
                )
                st.warning(
                    "Import LL+IM only from CSiBridge for this workflow. Do not import total service combination unless auto SDL components are disabled."
                )

            normalized = auto_load_settings_from_mapping(settings_data)
            st.session_state[BEAM_GIRDER_SLS_AUTO_LOAD_SETTINGS_KEY] = normalized.as_metadata()
            barrier = barrier_sidewalk_load_per_girder_kN_m(system, normalized)
            wearing = wearing_surface_load_per_girder_kN_m(system, normalized)
            other = other_sdl_load_per_girder_kN_m(system, normalized)
            summary = pd.DataFrame(
                [
                    {
                        "Component": "Barrier / Parapet / Sidewalk",
                        "Basis": "Total area both sides / number of girders",
                        "Input": f"A_total={normalized.barrier_sidewalk_total_area_both_sides_m2:.3f} m², A/side={normalized.barrier_sidewalk_area_per_side_m2:.3f} m²",
                        "w per girder (kN/m)": barrier if normalized.include_service_barrier_sidewalk else 0.0,
                    },
                    {
                        "Component": "Wearing surface",
                        "Basis": "thickness × tributary width × unit weight",
                        "Input": f"t={normalized.wearing_thickness_mm:.1f} mm, b_trib={system.effective_tributary_width_m:.3f} m",
                        "w per girder (kN/m)": wearing if normalized.include_service_wearing_surface else 0.0,
                    },
                    {
                        "Component": "Other SDL",
                        "Basis": normalized.other_sdl_mode,
                        "Input": f"q={normalized.other_sdl_area_load_kN_m2:.3f} kN/m² or w={normalized.other_sdl_line_load_kN_m_per_girder:.3f} kN/m",
                        "w per girder (kN/m)": other if normalized.include_service_other_sdl else 0.0,
                    },
                ]
            )
            st.dataframe(summary, use_container_width=True, hide_index=True)
            st.caption(
                f"Defaults: Barrier/Parapet/Sidewalk total area both sides = {DEFAULT_BARRIER_SIDEWALK_TOTAL_AREA_BOTH_SIDES_M2:.2f} m²; "
                f"wearing thickness = {DEFAULT_WEARING_THICKNESS_MM:.0f} mm; unit weight = {DEFAULT_CONCRETE_UNIT_WEIGHT_KN_M3:.0f} kN/m³."
            )

def _render_beam_girder_load_tables(force_unit: str, moment_unit: str) -> None:
    st.markdown("### Beam / Girder Loads")
    st.caption(
        "Beam/Girder load tables use explicit section-axis names: Mux is main vertical bending for typical girders and Vuy is vertical shear. "
        "ULS station rows feed the strength workspace; Bridge Precast I-Girder additionally auto-generates the noncomposite Construction Flexure demand. "
        "SLS rows remain available for staged service review."
    )
    _render_load_compact_cards(
        [
            {"title": "Workflow", "value": "Beam/Girder", "detail": "selected in Setup", "status": "info"},
            {"title": "Load model", "value": "ULS + SLS", "detail": "strength + service", "status": "info"},
            {"title": "SLS analysis", "value": "Preview selectable", "detail": "available in Analysis", "status": "info"},
            {"title": "Final staged check", "value": "Future", "detail": "not final-certified", "status": "neutral"},
        ],
        columns=4,
    )

    # LOADS.COMPACT1 — keep Beam/Girder load input decision-first by separating strength and service workflows.
    uls_tab, sls_tab = st.tabs(["ULS Loads", "SLS Loads"])
    with uls_tab:
        _ensure_beam_uls_default_template_for_workflow("bridge")
        st.markdown("#### ULS Bridge Beam/Girder Design Loads")
        st.caption(
            "Input factored station resultants from AASHTO LRFD strength combinations. "
            "Default combo is Strength I for ordinary gravity-controlled girder design, but users may add more combinations or import an envelope."
        )
        system = system_settings_from_mapping(st.session_state.get(BEAM_GIRDER_SYSTEM_SETTINGS_KEY))
        _, uls_template = _render_beam_uls_input_mode_panel(
            workflow_key="bridge",
            key_prefix="bridge_beam_uls",
            span_length_m=system.span_length_m,
        )
        _render_bridge_precast_construction_uls_inputs()
        if _active_is_precast_i_girder():
            st.markdown("#### Final Composite ULS — Imported FEA Demand")
            st.caption(
                "For Precast I-Girder, this station table is the final factored FEA strength demand after composite action. It is not reused as the Construction-stage demand."
            )
            from concrete_pmm_pro.ui.girder_axial_convention import render_axial_convention
            render_axial_convention()
        with st.expander("Import Bridge Beam/Girder ULS station loads from Excel / CSV", expanded=_active_is_precast_i_girder()):
            st.caption("Bridge ULS loads are station-based factored resultants. The same case name may repeat at different Station x values.")
            _render_workflow_import_tools(
                title="Bridge Beam/Girder ULS station-load import",
                table_name="Beam/Girder ULS",
                columns=BEAM_ULS_LOAD_COLUMNS,
                numeric_columns=["Station x (m)", "Mux", "Vuy", "Tu", "Muy", "Vux", "Nu"],
                state_key="beam_uls_loads_table",
                editor_key="beam_uls_loads_editor",
                key_prefix="bridge_beam_uls_station_loads",
                unique_key_columns=["Case Name", "Station x (m)"],
                template_df=uls_template,
                csi_girder=_active_is_precast_i_girder(),
                import_force_unit=force_unit,
                import_moment_unit=moment_unit,
            )
        if _active_is_precast_i_girder():
            from concrete_pmm_pro.ui.girder_csi_import import render_member_collection
            render_member_collection(state_key="beam_uls_loads_table", editor_key="beam_uls_loads_editor", key_prefix="bridge_beam_uls_station_loads")
        uls_df = _stringify_table(pd.DataFrame(st.session_state.get("beam_uls_loads_table")), BEAM_ULS_LOAD_COLUMNS)
        edited_uls = batch_data_editor(
            uls_df,
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            column_config={
                "Active": st.column_config.CheckboxColumn("Active"),
                "Station x (m)": st.column_config.TextColumn("Station x (m)", help="Station along girder length for station-based ULS design actions."),
                "Case Name": st.column_config.TextColumn("Case Name"),
                "Mux": st.column_config.TextColumn(f"Mux ({moment_unit})", help="Factored main bending about x-axis."),
                "Vuy": st.column_config.TextColumn(f"Vuy ({force_unit})", help="Factored vertical shear in y-direction."),
                "Tu": st.column_config.TextColumn(f"Tu ({moment_unit})", help="Factored torsion about member longitudinal axis."),
                "Muy": st.column_config.TextColumn(f"Muy ({moment_unit})", help="Optional lateral/minor bending about y-axis."),
                "Vux": st.column_config.TextColumn(f"Vux ({force_unit})", help="Optional lateral shear in x-direction."),
                "Nu": st.column_config.TextColumn(f"Nu ({force_unit})", help="Raw axial input. For unchanged CSiBridge P choose CSI tension-positive above; for already-converted Nu choose compression-positive. Table values are preserved."),
                "Note": st.column_config.TextColumn("Note"),
            },
            key="beam_uls_loads_editor",
            on_change=_sync_simple_load_editor_to_table,
            args=("beam_uls_loads_table", "beam_uls_loads_editor", BEAM_ULS_LOAD_COLUMNS),
            ui=st,
        )
        edited_uls = _stringify_table(edited_uls, BEAM_ULS_LOAD_COLUMNS)
        _store_editor_table_and_rerun_on_change(
            "beam_uls_loads_table",
            edited_uls,
            uls_df,
            BEAM_ULS_LOAD_COLUMNS,
        )

    with sls_tab:
        if _active_is_precast_i_girder():
            from concrete_pmm_pro.ui.girder_sls_import import render_import as render_sls_import
            render_sls_import(force_unit=force_unit, moment_unit=moment_unit, span_m=system.span_length_m)
            with st.expander("Automatic stage load settings", expanded=False):
                _render_beam_girder_auto_sls_load_component_inputs()
        else:
            _render_beam_girder_auto_sls_load_component_inputs()
    
        st.markdown("#### SLS Girder Service Loads")
        st.caption(
            "LOADS.SLS2C aligns this input area with Analysis: enter service actions by stage, not by detailed load-component dropdown. "
            "N and Mx are currently the primary elastic stress inputs; My, Vy, Vx, and T are stored for future checks."
        )
        st.info(
            "Stage meaning: Transfer = precast girder self-weight + Pe_transfer in Analysis; "
            "Construction = auto girder + wet deck/topping for legacy incremental inputs. "
            "Native CSI total SLS inputs use the imported resultant without adding DL/SDL again. "
            "Default native import adds app prestress separately. Do not include prestress in the Loads resultant for this default option; "
            "select the inclusive content option if CSI already includes prestress."
        )
    
        with (st.expander("Stage load tables and templates", expanded=False) if _active_is_precast_i_girder() else st.container()):
            stage_tabs = st.tabs([spec["title"] for spec in _beam_sls_stage_input_specs()])
            for spec, tab in zip(_beam_sls_stage_input_specs(), stage_tabs, strict=False):
                stage_label = spec["stage"]
                stage_key = _beam_sls_stage_key(stage_label)
                with tab:
                    _render_load_compact_cards(
                        [
                            {"title": "Check stage", "value": spec["title"], "detail": spec["action"], "status": "info"},
                            {"title": "Section basis", "value": spec["basis"], "detail": "same routing in Analysis", "status": "info"},
                            {"title": "Prestress handling", "value": "Added in Analysis", "detail": "do not double-count Pe", "status": "info"},
                        ],
                        columns=3,
                    )
                    st.caption(spec["note"])
                    current_sls_table = _normalize_beam_sls_load_table(pd.DataFrame(st.session_state.get("beam_sls_loads_table")))
    
                    def _replace_stage_rows(imported: pd.DataFrame, *, _stage_label: str = stage_label) -> None:
                        base_table = _normalize_beam_sls_load_table(pd.DataFrame(st.session_state.get("beam_sls_loads_table")))
                        st.session_state["beam_sls_loads_table"] = _beam_sls_table_after_stage_edit(base_table, _stage_label, imported)
    
                    def _append_stage_rows(imported: pd.DataFrame, *, _stage_label: str = stage_label) -> None:
                        base_table = _normalize_beam_sls_load_table(pd.DataFrame(st.session_state.get("beam_sls_loads_table")))
                        current_stage_rows = _beam_sls_stage_editor_rows(base_table, _stage_label)
                        combined_rows = _stringify_table(pd.concat([current_stage_rows, imported], ignore_index=True), BEAM_SLS_STAGE_EDITOR_COLUMNS)
                        st.session_state["beam_sls_loads_table"] = _beam_sls_table_after_stage_edit(base_table, _stage_label, combined_rows)
    
                    if not _active_is_precast_i_girder():
                        with st.expander(f"Import {spec['title']} station loads from Excel / CSV", expanded=False):
                            st.caption("Beam/Girder SLS loads are station-based inside each stage tab. Stage and load-component metadata are assigned by this tab.")
                            _render_workflow_import_tools(
                                title=f"{spec['title']} SLS station-load import",
                                table_name="Beam/Girder SLS",
                                columns=BEAM_SLS_STAGE_EDITOR_COLUMNS,
                                numeric_columns=["Station x (m)", "N", "Mx", "My", "Vy", "Vx", "T"],
                                state_key="beam_sls_loads_table",
                                editor_key=f"beam_sls_{stage_key}_loads_editor",
                                key_prefix=f"beam_sls_{stage_key}_station_loads",
                                default_values={"Section Basis": spec["basis"]},
                                unique_key_columns=["Case Name", "Station x (m)"],
                                stage_label=stage_label,
                                replace_callback=_replace_stage_rows,
                                append_callback=_append_stage_rows,
                            )
    
                    stage_editor_df = _beam_sls_stage_editor_rows(current_sls_table, stage_label)
                    if _active_is_precast_i_girder():
                        from concrete_pmm_pro.io.girder_sls_import import BANK_KEY as sls_bank_key
                        bank = pd.DataFrame(st.session_state.get(sls_bank_key, []))
                        if 'Stage' in bank and bank['Stage'].eq(stage_label).any():
                            st.caption("Imported CSI vectors are read-only here. Replace this stage through Import SLS loads above.")
                            st.dataframe(stage_editor_df.drop(columns=['Note']), hide_index=True, use_container_width=True)
                            continue
                    edited_stage = batch_data_editor(
                        stage_editor_df,
                        num_rows="dynamic",
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            "Active": st.column_config.CheckboxColumn("Active"),
                            "Station x (m)": st.column_config.TextColumn("Station x (m)", help="Station along girder length for this SLS stage check."),
                            "Case Name": st.column_config.TextColumn("Case Name"),
                            "Section Basis": st.column_config.SelectboxColumn(
                                "Section Basis",
                                options=BEAM_SECTION_BASIS_OPTIONS,
                                help="Recommended: Precast gross for Transfer/Construction; Composite transformed for Service.",
                            ),
                            "N": st.column_config.TextColumn(f"N ({force_unit}, compression +)", help="Service axial force. Compression is positive."),
                            "Mx": st.column_config.TextColumn(f"Mx ({moment_unit})", help="Service moment about x-axis. Sagging positive in girder SLS convention."),
                            "My": st.column_config.TextColumn(f"My ({moment_unit})", help="Optional service moment about y-axis."),
                            "Vy": st.column_config.TextColumn(f"Vy ({force_unit})", help="Optional vertical shear for future service shear/principal stress checks."),
                            "Vx": st.column_config.TextColumn(f"Vx ({force_unit})", help="Optional lateral shear in x-direction for future checks."),
                            "T": st.column_config.TextColumn(f"T ({moment_unit})", help="Optional service torsion for future torsion cracking checks."),
                            "Note": st.column_config.TextColumn("Note"),
                        },
                        key=f"beam_sls_{stage_key}_loads_editor",
                        on_change=_sync_beam_sls_stage_editor_to_table,
                        args=(f"beam_sls_{stage_key}_loads_editor", stage_label),
                        ui=st,
                    )
                    merged_sls_table = _beam_sls_table_after_stage_edit(current_sls_table, stage_label, edited_stage)
                    _store_editor_table_and_rerun_on_change(
                        "beam_sls_loads_table",
                        merged_sls_table,
                        current_sls_table,
                        BEAM_SLS_LOAD_COLUMNS,
                    )
    
        edited_sls = _normalize_beam_sls_load_table(pd.DataFrame(st.session_state.get("beam_sls_loads_table")))
    
        with st.expander("Combined SLS backend table used by Analysis", expanded=False):
            st.caption(
                "The UI is split into Transfer, Construction, and Service tabs, but Analysis and project save/load still use one normalized backend table."
            )
            st.dataframe(edited_sls, use_container_width=True, hide_index=True)
    
        stage_basis_warnings = _beam_sls_stage_basis_warnings(edited_sls)
        if stage_basis_warnings:
            with st.expander("SLS stage / section-basis guidance", expanded=True):
                for warning in stage_basis_warnings:
                    st.warning(warning)
    
    uls_result = _workflow_table_result(
        edited_uls,
        table_name="Beam/Girder ULS",
        numeric_columns=["Station x (m)", "Mux", "Vuy", "Tu", "Muy", "Vux", "Nu"],
        unique_key_columns=["Case Name", "Station x (m)"],
    )
    sls_result = _workflow_table_result(
        edited_sls,
        table_name="Beam/Girder SLS",
        numeric_columns=["Station x (m)", "N", "Mx", "My", "Vy", "Vx", "T"],
        unique_key_columns=["Case Name", "Station x (m)"],
    )
    validation_has_issues = any(result.errors or result.warnings for result in (uls_result, sls_result))
    with st.expander("Load input status", expanded=validation_has_issues):
        cols = st.columns(4)
        cols[0].metric("ULS rows", len(uls_result.load_cases))
        cols[1].metric("SLS rows", len(sls_result.load_cases))
        cols[2].metric("ULS errors", len(uls_result.errors))
        cols[3].metric("SLS errors", len(sls_result.errors))
        for result in (uls_result, sls_result):
            if result.errors:
                for error in result.errors:
                    st.error(error)
            for warning in result.warnings:
                st.warning(warning)
            for info in result.info:
                st.info(info)

    with st.expander("Beam/Girder load table scope", expanded=False):
        st.write("- ULS table supplies final/imported station actions to the Flexure, Shear, and Torsion strength workspace.")
        st.write("- SLS table uses three engineer-facing stages instead of a detailed Load Component dropdown.")
        st.write("- Transfer stage: external action is precast girder self-weight; Analysis must include Pe_transfer/initial prestress for a meaningful transfer check.")
        st.write("- Construction stage: external action is precast girder plus wet deck/topping before composite action.")
        st.write("- Service stage: use auto SDL after composite plus user/imported LL+IM. Do not import total service combo unless auto SDL components are disabled.")
        st.write("- Bridge Precast I-Girder Construction Flexure can auto-generate noncomposite demand; Final Composite flexural resistance remains REVIEW until its composite strength route is implemented.")

def _render_building_beam_girder_load_tables(force_unit: str, moment_unit: str) -> None:
    st.markdown("### Building Beam / Girder Loads")
    st.caption(
        "ACI 318 Building Beam/Girder load workflow. ULS uses the existing station-based girder table; "
        "SLS Transfer/Construction are auto-basis previews, while Service is generated from building SDL/LL area loads."
    )
    _render_load_compact_cards(
        [
            {"title": "Workflow", "value": "Building Beam/Girder", "detail": "selected in Setup", "status": "info"},
            {"title": "Design code", "value": "ACI 318", "detail": "building route", "status": "info"},
            {"title": "Transfer/Construction SLS", "value": "Auto basis", "detail": "self-weight/topping", "status": "info"},
            {"title": "Service SLS", "value": "SDL/LL input", "detail": "building service loads", "status": "info"},
        ],
        columns=4,
    )

    # LOADS.COMPACT1 — Building uses the same compact ULS/SLS split without bridge-only SDL tools.
    uls_tab, sls_tab = st.tabs(["ULS Loads", "SLS Loads"])
    with uls_tab:
        _ensure_beam_uls_default_template_for_workflow("building")
        st.markdown("#### ULS Building Beam/Girder Design Loads")
        st.caption(
            "Input factored station resultants from ACI 318-19 strength combinations. "
            "Default combo is ACI19-ULS-2 for ordinary gravity-controlled beam/girder design, but users may add more combinations or import an envelope."
        )
        system = system_settings_from_mapping(st.session_state.get(BEAM_GIRDER_SYSTEM_SETTINGS_KEY))
        _, uls_template = _render_beam_uls_input_mode_panel(
            workflow_key="building",
            key_prefix="building_beam_uls",
            span_length_m=system.span_length_m,
        )
        with st.expander("Import Building Beam/Girder ULS station loads from Excel / CSV", expanded=False):
            _render_workflow_import_tools(
                title="Building Beam/Girder ULS station-load import",
                table_name="Building Beam/Girder ULS",
                columns=BEAM_ULS_LOAD_COLUMNS,
                numeric_columns=["Station x (m)", "Mux", "Vuy", "Tu", "Muy", "Vux", "Nu"],
                state_key="beam_uls_loads_table",
                editor_key="building_beam_uls_loads_editor",
                key_prefix="building_beam_uls_station_loads",
                unique_key_columns=["Case Name", "Station x (m)"],
                template_df=uls_template,
            )
        uls_df = _stringify_table(pd.DataFrame(st.session_state.get("beam_uls_loads_table")), BEAM_ULS_LOAD_COLUMNS)
        edited_uls = batch_data_editor(
            uls_df,
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            column_config={
                "Active": st.column_config.CheckboxColumn("Active"),
                "Station x (m)": st.column_config.TextColumn("Station x (m)", help="Station along building girder length for ULS actions."),
                "Case Name": st.column_config.TextColumn("Case Name"),
                "Mux": st.column_config.TextColumn(f"Mux ({moment_unit})", help="Factored main bending about x-axis."),
                "Vuy": st.column_config.TextColumn(f"Vuy ({force_unit})", help="Factored vertical shear in y-direction."),
                "Tu": st.column_config.TextColumn(f"Tu ({moment_unit})", help="Factored torsion about member longitudinal axis."),
                "Muy": st.column_config.TextColumn(f"Muy ({moment_unit})", help="Optional lateral/minor bending about y-axis."),
                "Vux": st.column_config.TextColumn(f"Vux ({force_unit})", help="Optional lateral shear in x-direction."),
                "Nu": st.column_config.TextColumn(f"Nu ({force_unit})", help="Optional axial force for frame action."),
                "Note": st.column_config.TextColumn("Note"),
            },
            key="building_beam_uls_loads_editor",
            on_change=_sync_simple_load_editor_to_table,
            args=("beam_uls_loads_table", "building_beam_uls_loads_editor", BEAM_ULS_LOAD_COLUMNS),
            ui=st,
        )
        edited_uls = _stringify_table(edited_uls, BEAM_ULS_LOAD_COLUMNS)
        _store_editor_table_and_rerun_on_change(
            "beam_uls_loads_table",
            edited_uls,
            uls_df,
            BEAM_ULS_LOAD_COLUMNS,
        )

    with sls_tab:
        _render_building_beam_girder_service_load_inputs()
    
    uls_result = _workflow_table_result(
        edited_uls,
        table_name="Building Beam/Girder ULS",
        numeric_columns=["Station x (m)", "Mux", "Vuy", "Tu", "Muy", "Vux", "Nu"],
        unique_key_columns=["Case Name", "Station x (m)"],
    )
    validation_has_issues = bool(uls_result.errors or uls_result.warnings)
    with st.expander("Load input status", expanded=validation_has_issues):
        cols = st.columns(3)
        cols[0].metric("ULS rows", len(uls_result.load_cases))
        cols[1].metric("ULS errors", len(uls_result.errors))
        cols[2].metric("SLS load source", "Auto + SDL/LL")
        for error in uls_result.errors:
            st.error(error)
        for warning in uls_result.warnings:
            st.warning(warning)
        for info in uls_result.info:
            st.info(info)

    with st.expander("Building Beam/Girder load table scope", expanded=False):
        st.write("- Transfer SLS: app basis is precast girder self-weight + Pe_transfer; no SLS load table is required by default.")
        st.write("- Construction SLS: app basis is girder self-weight + wet topping/slab + Pe_construction when topping metadata is available.")
        st.write("- Service SLS: use Building SDL/LL area loads with tributary width; topping/slab is not re-entered here.")
        st.write("- Bridge-only barrier/parapet/sidewalk, wearing surface, and CSiBridge LL+IM are intentionally hidden.")





def _crossbeam_member_length_m() -> float:
    try:
        return float(st.session_state.get("crossbeam_ui1_length_m", 20.0) or 20.0)
    except (TypeError, ValueError):
        return 20.0


def _crossbeam_effective_prestress_link() -> dict[str, Any]:
    return canonical_effective_prestress_link(
        st.session_state.get(CB_EFFECTIVE_PRESTRESS_LOADS_LINK_KEY)
    )


def _crossbeam_station_force_contract() -> dict[str, Any]:
    """Return the fixed canonical Crossbeam station-force contract.

    Legacy source metadata remains serializable for Project JSON compatibility,
    but it is not exposed or required by the compact Loads workflow. New imports
    always use the app's canonical units, axes, signs, and fixed stage tabs.
    """

    link = _crossbeam_effective_prestress_link()
    current = st.session_state.get(CB_STATION_FORCE_CONTRACT_KEY)
    if not isinstance(current, dict):
        current = default_station_force_contract(effective_prestress_link=link)
    contract = canonical_station_force_contract(current, effective_prestress_link=link)
    contract = canonical_storage_contract(contract)
    st.session_state[CB_STATION_FORCE_CONTRACT_KEY] = contract
    return contract


def _render_crossbeam_station_force_contract() -> dict[str, Any]:
    """Resolve the canonical contract without adding user-facing metadata controls."""

    contract = _crossbeam_station_force_contract()
    st.session_state[CB_STATION_FORCE_CONTRACT_KEY] = contract
    _sync_workflow_load_tables_metadata()
    return contract


def _render_crossbeam_station_force_import_tools(
    *,
    title: str,
    table_name: str,
    columns: list[str],
    state_key: str,
    editor_key: str,
    key_prefix: str,
    template_df: pd.DataFrame,
    contract: Mapping[str, Any],
    response_type: str,
    member_length_m: float,
) -> None:
    """Import selected station forces using the familiar member-workflow UX."""

    template = _stringify_table(template_df, columns)
    st.markdown(f"**{title}**")
    st.caption("Download template → fill selected station-force rows → upload → preview → replace or append.")
    st.dataframe(template, use_container_width=True, hide_index=True)
    dl_cols = st.columns(2)
    with dl_cols[0]:
        st.download_button(
            "Download Excel template",
            data=_workflow_template_bytes(
                template,
                sheet_name=table_name,
                instructions=_workflow_template_instructions(columns),
            ),
            file_name=f"{key_prefix}_template.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key=f"{key_prefix}_xlsx_template_download",
        )
    with dl_cols[1]:
        st.download_button(
            "Download CSV template",
            data=template.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"{key_prefix}_template.csv",
            mime="text/csv",
            use_container_width=True,
            key=f"{key_prefix}_csv_template_download",
        )

    uploaded = st.file_uploader(
        f"Upload {title}",
        type=IMPORT_FILE_TYPES,
        help="Supported files: .xlsx or .csv. The first Excel sheet is read.",
        key=f"{key_prefix}_import_file",
    )
    if uploaded is None:
        return
    try:
        raw = _read_uploaded_load_table(uploaded)
        imported = prepare_imported_workflow_load_table(raw, columns)
        canonical_rows = normalize_station_force_rows(
            imported.to_dict(orient="records"),
            contract=contract,
            response_type=response_type,
            rows_are_canonical=True,
        )
        canonical_df = _stringify_table(pd.DataFrame(canonical_rows), columns)
    except Exception as exc:  # pragma: no cover - UI guardrail
        st.error(f"Could not read station-force import file: {exc}")
        return
    if canonical_df.empty:
        st.warning("The uploaded file does not contain any non-blank station-force rows.")
        return

    replace_validation = validate_station_force_rows(
        canonical_rows,
        contract=contract,
        member_length_m=member_length_m,
        response_type=response_type,
        rows_are_canonical=True,
    )
    current = _stringify_table(pd.DataFrame(st.session_state.get(state_key)), columns)
    combined = _stringify_table(pd.concat([current, canonical_df], ignore_index=True), columns)
    append_validation = (
        replace_validation
        if replace_validation.errors
        else validate_station_force_rows(
            combined.to_dict(orient="records"),
            contract=contract,
            member_length_m=member_length_m,
            response_type=response_type,
            rows_are_canonical=True,
        )
    )

    st.markdown("**Canonical import preview — kN / kN·m**")
    st.dataframe(canonical_df, use_container_width=True, hide_index=True)
    if replace_validation.errors:
        with st.expander("Import validation errors", expanded=True):
            for error in replace_validation.errors:
                st.error(error)
    else:
        st.success("Import validation passed for Replace.")
    for warning in replace_validation.warnings:
        st.warning(warning)

    actions = st.columns(2)
    with actions[0]:
        if st.button(
            "Replace current rows",
            type="primary",
            use_container_width=True,
            disabled=bool(replace_validation.errors),
            key=f"{key_prefix}_replace_import",
        ):
            st.session_state[state_key] = canonical_df
            st.session_state.pop(editor_key, None)
            _sync_workflow_load_tables_metadata()
            st.success("Imported canonical rows replaced the current table.")
            st.rerun()
    with actions[1]:
        if st.button(
            "Append imported rows",
            use_container_width=True,
            disabled=bool(append_validation.errors),
            help=(
                "Append is blocked when the combined table would contain duplicate Case/Stage/Station/Check Point rows."
                if append_validation.errors
                else None
            ),
            key=f"{key_prefix}_append_import",
        ):
            st.session_state[state_key] = combined
            st.session_state.pop(editor_key, None)
            _sync_workflow_load_tables_metadata()
            st.success("Imported canonical rows appended to the current table.")
            st.rerun()


def _render_crossbeam_sls_stage_import_tools(
    *,
    stage_label: str,
    title: str,
    table_name: str,
    key_prefix: str,
    template_df: pd.DataFrame,
    contract: Mapping[str, Any],
    member_length_m: float,
) -> None:
    """Import one fixed SLS stage while retaining one Project-JSON backend table."""
    stage = canonical_sls_stage(stage_label)
    columns = CROSSBEAM_SLS_STAGE_EDITOR_COLUMNS
    template = _stringify_table(template_df, columns)
    st.markdown(f"**{title}**")
    st.caption(
        "Download template → fill selected station-force rows → upload → preview → replace or append. "
        f"Stage is assigned automatically as {stage}."
    )
    st.dataframe(template, use_container_width=True, hide_index=True)
    dl_cols = st.columns(2)
    with dl_cols[0]:
        st.download_button(
            "Download Excel template",
            data=_workflow_template_bytes(
                template,
                sheet_name=table_name,
                instructions=_workflow_template_instructions(columns)
                + [{"Field": "Stage", "Instruction": f"All rows in this template are assigned automatically to {stage} by the app."}],
            ),
            file_name=f"{key_prefix}_template.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key=f"{key_prefix}_xlsx_template_download",
        )
    with dl_cols[1]:
        st.download_button(
            "Download CSV template",
            data=template.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"{key_prefix}_template.csv",
            mime="text/csv",
            use_container_width=True,
            key=f"{key_prefix}_csv_template_download",
        )
    uploaded = st.file_uploader(
        f"Upload {title}",
        type=IMPORT_FILE_TYPES,
        help="Supported files: .xlsx or .csv. The first Excel sheet is read.",
        key=f"{key_prefix}_import_file",
    )
    if uploaded is None:
        return
    try:
        raw = _read_uploaded_load_table(uploaded)
        imported = prepare_imported_workflow_load_table(raw, columns)
        imported["Stage"] = stage
        imported_full = _stringify_table(imported, CROSSBEAM_SLS_LOAD_COLUMNS)
        canonical_rows = normalize_station_force_rows(
            imported_full.to_dict(orient="records"),
            contract=contract,
            response_type="SLS",
            rows_are_canonical=True,
        )
        canonical_full = _stringify_table(pd.DataFrame(canonical_rows), CROSSBEAM_SLS_LOAD_COLUMNS)
        canonical_visible = _stringify_table(canonical_full, columns)
    except Exception as exc:  # pragma: no cover - UI guardrail
        st.error(f"Could not read station-force import file: {exc}")
        return
    if canonical_full.empty:
        st.warning("The uploaded file does not contain any non-blank station-force rows.")
        return
    replace_validation = validate_station_force_rows(
        canonical_full.to_dict(orient="records"),
        contract=contract,
        member_length_m=member_length_m,
        response_type="SLS",
        rows_are_canonical=True,
        expected_sls_stage=stage,
    )
    current_full = _normalize_crossbeam_sls_load_table(pd.DataFrame(st.session_state.get(CROSSBEAM_SLS_LOAD_TABLE_KEY)))
    current_stage_visible = _crossbeam_sls_stage_editor_rows(current_full, stage)
    combined_visible = _stringify_table(pd.concat([current_stage_visible, canonical_visible], ignore_index=True), columns)
    combined_full = _crossbeam_sls_table_after_stage_edit(current_full, stage, combined_visible)
    combined_stage_full = combined_full[combined_full["Stage"].map(canonical_sls_stage) == stage].copy()
    append_validation = (
        replace_validation
        if replace_validation.errors
        else validate_station_force_rows(
            combined_stage_full.to_dict(orient="records"),
            contract=contract,
            member_length_m=member_length_m,
            response_type="SLS",
            rows_are_canonical=True,
            expected_sls_stage=stage,
        )
    )
    st.markdown("**Canonical import preview — kN / kN·m**")
    st.dataframe(canonical_visible, use_container_width=True, hide_index=True)
    if replace_validation.errors:
        with st.expander("Import validation errors", expanded=True):
            for error in replace_validation.errors:
                st.error(error)
    else:
        st.success(f"{stage} import validation passed for Replace.")
    for warning in replace_validation.warnings:
        st.warning(warning)
    actions = st.columns(2)
    stage_key = "transfer" if stage == "Transfer stage" else "service"
    with actions[0]:
        if st.button(
            "Replace current stage rows",
            type="primary",
            use_container_width=True,
            disabled=bool(replace_validation.errors),
            key=f"{key_prefix}_replace_import",
        ):
            st.session_state[CROSSBEAM_SLS_LOAD_TABLE_KEY] = _crossbeam_sls_table_after_stage_edit(
                current_full, stage, canonical_visible
            )
            st.session_state.pop(f"crossbeam_sls_{stage_key}_loads_editor", None)
            _sync_workflow_load_tables_metadata()
            st.success(f"Imported canonical rows replaced the current {stage} table.")
            st.rerun()
    with actions[1]:
        if st.button(
            "Append imported rows",
            use_container_width=True,
            disabled=bool(append_validation.errors),
            help=(
                "Append is blocked when the stage table would contain duplicate Case/Station/Check Point rows."
                if append_validation.errors
                else None
            ),
            key=f"{key_prefix}_append_import",
        ):
            st.session_state[CROSSBEAM_SLS_LOAD_TABLE_KEY] = combined_full
            st.session_state.pop(f"crossbeam_sls_{stage_key}_loads_editor", None)
            _sync_workflow_load_tables_metadata()
            st.success(f"Imported canonical rows appended to {stage}.")
            st.rerun()


def _render_crossbeam_uls_sls_load_tables(force_unit: str, moment_unit: str) -> None:
    """Render selected station-force ULS plus separate SLS Transfer/Service imports."""
    del force_unit, moment_unit
    member_length_m = _crossbeam_member_length_m()
    st.markdown("### Portal Frame Crossbeam — Selected Station Forces")
    st.caption(
        "Use the established member workflow: select the design-force rows required at each station in the external FEA program, then import row-coupled P, V2, T, and M3. Raw element I/J-end output is not required."
    )
    contract = _render_crossbeam_station_force_contract()

    edited_uls = _stringify_table(
        pd.DataFrame(st.session_state.get(CROSSBEAM_ULS_LOAD_TABLE_KEY)),
        CROSSBEAM_ULS_LOAD_COLUMNS,
    )
    uls_tab, sls_tab = st.tabs(["ULS Loads", "SLS Loads"])
    with uls_tab:
        st.markdown("#### ULS final-stage design forces")
        st.caption(
            "Import factored final-stage combinations. Do not combine independent maxima; every P/V2/T/M3 row must come from one FEA output state."
        )
        uls_template = pd.DataFrame(
            [
                {
                    "Active": False,
                    "Station s (m)": 1.500,
                    "Check Point": "C1-Right",
                    "Case Name": "ULS-01",
                    "P": 0.0,
                    "V2": 0.0,
                    "T": 0.0,
                    "M3": 0.0,
                    "Note": "Selected factored response at the design station.",
                },
                {
                    "Active": False,
                    "Station s (m)": 10.000,
                    "Check Point": "Midspan",
                    "Case Name": "ULS-01",
                    "P": 0.0,
                    "V2": 0.0,
                    "T": 0.0,
                    "M3": 0.0,
                    "Note": "Check Point is optional unless duplicate station rows must be distinguished.",
                },
            ],
            columns=CROSSBEAM_ULS_LOAD_COLUMNS,
        )
        with st.expander("Import Crossbeam ULS station forces from Excel / CSV", expanded=False):
            _render_crossbeam_station_force_import_tools(
                title="Crossbeam ULS station-force import",
                table_name="Crossbeam ULS",
                columns=CROSSBEAM_ULS_LOAD_COLUMNS,
                state_key=CROSSBEAM_ULS_LOAD_TABLE_KEY,
                editor_key=CROSSBEAM_ULS_EDITOR_KEY,
                key_prefix="crossbeam_uls_station_forces",
                template_df=uls_template,
                contract=contract,
                response_type="ULS",
                member_length_m=member_length_m,
            )
        uls_df = _stringify_table(
            pd.DataFrame(st.session_state.get(CROSSBEAM_ULS_LOAD_TABLE_KEY)),
            CROSSBEAM_ULS_LOAD_COLUMNS,
        )
        edited_uls = batch_data_editor(
            uls_df,
            num_rows="dynamic",
            use_container_width=True,
            hide_index=True,
            column_config={
                "Active": st.column_config.CheckboxColumn("Active", width="small"),
                "Station s (m)": st.column_config.TextColumn("Station s (m)", width="small"),
                "Check Point": st.column_config.TextColumn("Check Point", width="medium"),
                "Case Name": st.column_config.TextColumn("Case / Combination", width="medium"),
                "P": st.column_config.TextColumn("P (kN; compression +)", width="small"),
                "V2": st.column_config.TextColumn("V2 (kN)", width="small"),
                "T": st.column_config.TextColumn("T (kN·m)", width="small"),
                "M3": st.column_config.TextColumn("M3 (kN·m; sagging +)", width="small"),
                "Note": st.column_config.TextColumn("Note", width="large"),
            },
            key=CROSSBEAM_ULS_EDITOR_KEY,
            on_change=_sync_simple_load_editor_to_table,
            args=(CROSSBEAM_ULS_LOAD_TABLE_KEY, CROSSBEAM_ULS_EDITOR_KEY, CROSSBEAM_ULS_LOAD_COLUMNS),
            ui=st,
        )
        edited_uls = _stringify_table(edited_uls, CROSSBEAM_ULS_LOAD_COLUMNS)
        _store_editor_table_and_rerun_on_change(
            CROSSBEAM_ULS_LOAD_TABLE_KEY, edited_uls, uls_df, CROSSBEAM_ULS_LOAD_COLUMNS
        )

    with sls_tab:
        st.markdown("#### SLS design forces")
        st.caption(
            "SLS is split into At Transfer and At Service. Each sub-tab assigns its stage automatically so the two prestress states cannot be mixed in one import."
        )
        transfer_tab, service_tab = st.tabs(["At Transfer", "At Service"])
        stage_specs = [
            {
                "tab": transfer_tab,
                "stage": "Transfer stage",
                "key": "transfer",
                "title": "SLS At Transfer",
                "case": "SLS-TR-01",
                "caption": (
                    "Import transfer-stage FEA responses using immediate-loss prestress only: Friction, Anchorage Set, and Elastic Shortening. "
                    "Do not apply the final Time-Dependent loss at this stage."
                ),
                "note": "Selected transfer-stage response using the verified transfer-age support/contact and loading state.",
            },
            {
                "tab": service_tab,
                "stage": "Final service stage",
                "key": "service",
                "title": "SLS At Service",
                "case": "SLS-SERV-01",
                "caption": (
                    "Import final-service FEA responses after the adopted uniform final prestress loss has been applied once and the portal-frame model has calculated secondary prestress."
                ),
                "note": "Selected final-service response including primary and secondary prestress once.",
            },
        ]
        for spec in stage_specs:
            with spec["tab"]:
                _render_load_compact_cards(
                    [
                        {
                            "title": "Check stage",
                            "value": spec["title"].upper(),
                            "detail": spec["stage"],
                            "status": "info",
                        },
                        {
                            "title": "Prestress state",
                            "value": (
                                "IMMEDIATE LOSSES"
                                if spec["stage"] == "Transfer stage"
                                else f"FINAL LOSS {float(contract.get('adopted_total_loss_percent') or 0.0):.3f}%"
                            ),
                            "detail": (
                                "Friction + Anchorage Set + ES"
                                if spec["stage"] == "Transfer stage"
                                else "primary + secondary response from FEA"
                            ),
                            "status": "info",
                        },
                    ],
                    columns=2,
                )
                st.caption(spec["caption"])
                stage_template = pd.DataFrame(
                    [
                        {
                            "Active": False,
                            "Station s (m)": 1.500,
                            "Check Point": "C1-Right",
                            "Case Name": spec["case"],
                            "P": 0.0,
                            "V2": 0.0,
                            "T": 0.0,
                            "M3": 0.0,
                            "Note": spec["note"],
                        },
                        {
                            "Active": False,
                            "Station s (m)": 10.000,
                            "Check Point": "Midspan",
                            "Case Name": spec["case"],
                            "P": 0.0,
                            "V2": 0.0,
                            "T": 0.0,
                            "M3": 0.0,
                            "Note": "Selected row-coupled SLS response at this stage.",
                        },
                    ],
                    columns=CROSSBEAM_SLS_STAGE_EDITOR_COLUMNS,
                )
                with st.expander(f"Import {spec['title']} station forces from Excel / CSV", expanded=False):
                    _render_crossbeam_sls_stage_import_tools(
                        stage_label=spec["stage"],
                        title=f"Crossbeam {spec['title']} station-force import",
                        table_name=f"Crossbeam {spec['title']}",
                        key_prefix=f"crossbeam_sls_{spec['key']}_station_forces",
                        template_df=stage_template,
                        contract=contract,
                        member_length_m=member_length_m,
                    )
                current_sls_table = _normalize_crossbeam_sls_load_table(
                    pd.DataFrame(st.session_state.get(CROSSBEAM_SLS_LOAD_TABLE_KEY))
                )
                stage_editor_df = _crossbeam_sls_stage_editor_rows(current_sls_table, spec["stage"])
                editor_key = f"crossbeam_sls_{spec['key']}_loads_editor"
                edited_stage = batch_data_editor(
                    stage_editor_df,
                    num_rows="dynamic",
                    use_container_width=True,
                    hide_index=True,
                    column_config={
                        "Active": st.column_config.CheckboxColumn("Active", width="small"),
                        "Station s (m)": st.column_config.TextColumn("Station s (m)", width="small"),
                        "Check Point": st.column_config.TextColumn("Check Point", width="medium"),
                        "Case Name": st.column_config.TextColumn("Case / Combination", width="medium"),
                        "P": st.column_config.TextColumn("P (kN; compression +)", width="small"),
                        "V2": st.column_config.TextColumn("V2 (kN)", width="small"),
                        "T": st.column_config.TextColumn("T (kN·m)", width="small"),
                        "M3": st.column_config.TextColumn("M3 (kN·m; sagging +)", width="small"),
                        "Note": st.column_config.TextColumn("Note", width="large"),
                    },
                    key=editor_key,
                    on_change=_sync_crossbeam_sls_stage_editor_to_table,
                    args=(editor_key, spec["stage"]),
                    ui=st,
                )
                edited_stage = _stringify_table(edited_stage, CROSSBEAM_SLS_STAGE_EDITOR_COLUMNS)
                merged = _crossbeam_sls_table_after_stage_edit(current_sls_table, spec["stage"], edited_stage)
                if not _dataframes_equal_for_editor(
                    current_sls_table, merged, CROSSBEAM_SLS_LOAD_COLUMNS
                ):
                    st.session_state[CROSSBEAM_SLS_LOAD_TABLE_KEY] = merged
                    _sync_workflow_load_tables_metadata()

    full_sls = _normalize_crossbeam_sls_load_table(
        pd.DataFrame(st.session_state.get(CROSSBEAM_SLS_LOAD_TABLE_KEY))
    )
    transfer_rows = full_sls[full_sls["Stage"].map(canonical_sls_stage) == "Transfer stage"].copy()
    service_rows = full_sls[full_sls["Stage"].map(canonical_sls_stage) == "Final service stage"].copy()
    handoff = build_station_force_analysis_handoff(
        uls_rows=edited_uls.to_dict(orient="records"),
        sls_transfer_rows=transfer_rows.to_dict(orient="records"),
        sls_service_rows=service_rows.to_dict(orient="records"),
        contract=contract,
        member_length_m=member_length_m,
    )
    st.session_state[CB_STATION_FORCE_VALIDATION_KEY] = handoff
    uls_validation = handoff["uls_validation"]
    transfer_validation = handoff["sls_transfer_validation"]
    service_validation = handoff["sls_service_validation"]
    ready = bool(handoff.get("ready_for_analysis"))
    _render_load_compact_cards(
        [
            {
                "title": "ULS Final Stage",
                "value": str(uls_validation.get("active_rows", 0)),
                "detail": f"{uls_validation.get('cases', 0)} cases · {uls_validation.get('stations', 0)} stations",
                "status": "ready" if uls_validation.get("ready") else "warning",
            },
            {
                "title": "SLS At Transfer",
                "value": str(transfer_validation.get("active_rows", 0)),
                "detail": f"{transfer_validation.get('cases', 0)} cases · {transfer_validation.get('stations', 0)} stations",
                "status": "ready" if transfer_validation.get("ready") else "warning",
            },
            {
                "title": "SLS At Service",
                "value": str(service_validation.get("active_rows", 0)),
                "detail": f"{service_validation.get('cases', 0)} cases · {service_validation.get('stations', 0)} stations",
                "status": "ready" if service_validation.get("ready") else "warning",
            },
            {
                "title": "Analysis input",
                "value": "READY" if ready else "REVIEW",
                "detail": "ULS + Transfer + Service handoff; no solver run",
                "status": "ready" if ready else "warning",
            },
        ],
        columns=4,
    )
    all_errors = list(
        dict.fromkeys(
            uls_validation.get("errors", [])
            + transfer_validation.get("errors", [])
            + service_validation.get("errors", [])
        )
    )
    all_warnings = list(
        dict.fromkeys(
            uls_validation.get("warnings", [])
            + transfer_validation.get("warnings", [])
            + service_validation.get("warnings", [])
        )
    )
    with st.expander("Crossbeam station-force validation", expanded=bool(all_errors)):
        if ready:
            st.success(
                f"CANONICAL ULS + SLS TRANSFER + SLS SERVICE INPUT READY · Handoff {str(handoff.get('fingerprint') or '')[:12]}"
            )
        for error in all_errors:
            st.error(error)
        for warning in all_warnings:
            st.warning(warning)
        st.caption(
            "Check Point is optional for one selected row at a station. Use labels such as C1-Left/C1-Right only when multiple rows share the same Case/Stage/Station."
        )


def _commercial_load_dashboard_cards(force_unit: str, moment_unit: str, settings: AnalysisModeSettings) -> list[dict[str, object]]:
    """Return visual-only dashboard cards for the Loads workspace."""

    def _df_from_key(key: str) -> pd.DataFrame:
        value = st.session_state.get(key, [])
        try:
            return pd.DataFrame(value)
        except Exception:
            return pd.DataFrame()

    tables = [
        _df_from_key("column_uls_loads_table"),
        _df_from_key("column_sls_loads_table"),
        _df_from_key("beam_uls_loads_table"),
        _df_from_key("beam_sls_loads_table"),
        _df_from_key("building_beam_girder_uls_loads_table"),
        _df_from_key(CROSSBEAM_ULS_LOAD_TABLE_KEY),
        _df_from_key(CROSSBEAM_SLS_LOAD_TABLE_KEY),
    ]
    total_rows = sum(len(df) for df in tables if not df.empty)
    active_rows = 0
    for df in tables:
        if "Active" in df.columns:
            active_rows += int(pd.Series(df["Active"]).fillna(False).astype(bool).sum())
    workflow_label = analysis_mode_label(settings)
    sls_source = "Auto + table" if settings.member_type in {"beam_girder", "building_beam_girder"} else ("Crossbeam At Transfer + At Service" if settings.member_type == "portal_frame_crossbeam" else "Manual table")
    if settings.member_type == "portal_frame_crossbeam":
        return [
            {"title": "Workflow", "value": workflow_label, "detail": "Selected in Setup", "status": "info"},
            {"title": "Input rows", "value": f"{total_rows:,}", "detail": f"{active_rows:,} active rows", "status": "ready" if active_rows else "warning"},
            {"title": "Load tables", "value": "ULS + 2 SLS", "detail": "Final · Transfer · Service", "status": "info"},
        ]
    return [
        {"title": "Workflow", "value": workflow_label, "detail": "Selected in Setup", "status": "info"},
        {"title": "Input rows", "value": f"{total_rows:,}", "detail": f"{active_rows:,} active rows", "status": "ready" if active_rows else "warning"},
        {"title": "Units", "value": f"{force_unit} / {moment_unit}", "detail": "Load-entry display units", "status": "neutral"},
        {"title": "SLS source", "value": sls_source, "detail": "Stage rows remain auditable", "status": "info"},
    ]


def render_loads_page() -> None:
    settings = _analysis_mode_from_session_state()
    load_page_description = (
        "Manage compact ULS and SLS station-force tables for the active Crossbeam workflow."
        if settings.member_type == "portal_frame_crossbeam"
        else "Manage ULS/SLS demand inputs with workflow-specific tables, unit controls, validation, and stage-aware service-load routing."
    )
    render_page_header(
        "Loads",
        load_page_description,
        icon="LD",
        kicker="Load workspace",
        badge="Demand inputs",
        accent="amber",
    )

    _ensure_workflow_load_tables_initialized()
    _render_load_workflow_notice()

    if settings.member_type == "portal_frame_crossbeam":
        force_unit = CROSSBEAM_CANONICAL_FORCE_UNIT
        moment_unit = CROSSBEAM_CANONICAL_MOMENT_UNIT
    else:
        unit_cols = st.columns(2)
        with unit_cols[0]:
            force_unit = st.selectbox(
                "Force unit",
                FORCE_UNIT_OPTIONS,
                index=0,
                help="Unit used by axial and shear columns in the active load tables.",
            )
        with unit_cols[1]:
            moment_unit = st.selectbox(
                "Moment unit",
                MOMENT_UNIT_OPTIONS,
                index=0,
                help="Unit used by moment and torsion columns in the active load tables.",
            )

    render_metric_cards(_commercial_load_dashboard_cards(force_unit, moment_unit, settings))
    render_section_bar("Load input tables", "ULS/SLS cases are edited below and remain the source of truth for analysis.", mark="Σ")

    if settings.member_type != "portal_frame_crossbeam":
        with st.expander("Axis convention for load input", expanded=False):
            _render_axis_convention_panel()

    if settings.member_type == "portal_frame_crossbeam":
        _render_crossbeam_uls_sls_load_tables(force_unit, moment_unit)
    elif settings.member_type == "beam_girder":
        _render_beam_girder_load_tables(force_unit, moment_unit)
    elif settings.member_type == "building_beam_girder":
        _render_building_beam_girder_load_tables(force_unit, moment_unit)
    else:
        _render_column_load_tables(force_unit, moment_unit)
