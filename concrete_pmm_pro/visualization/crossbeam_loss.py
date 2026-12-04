"""Native component-preview figure, shared unchanged with the report."""
from __future__ import annotations
from typing import Any
from math import isfinite
import plotly.graph_objects as go
from .crossbeam_tendon import _base_figure_layout

def _anchorage_force_profile_figure(
    station_rows: list[dict[str, Any]],
    end_rows: list[dict[str, Any]],
    *,
    tendon_id: str,
    length_m: float,
) -> go.Figure:
    """Return a component-scoped tendon-force comparison for anchorage seating QA.

    The chart is intentionally read-only. PTLOSS2R2 plots validated single-end and
    simultaneous-both-end component previews while Pe/Pe_eff remains locked.
    """

    selected = [
        row for row in station_rows if str(row.get("Tendon ID") or "") == str(tendon_id)
    ]
    by_station: dict[float, dict[str, Any]] = {}
    for row in selected:
        station = round(float(row.get("s (m)") or 0.0), 9)
        by_station[station] = row
    rows = [by_station[key] for key in sorted(by_station)]

    fig = go.Figure()
    if not rows:
        fig.update_layout(
            **_base_figure_layout(
                f"Tendon force profile — {tendon_id}",
                "Station s (m)",
                "Tendon force P (kN)",
                height=430,
            )
        )
        return fig

    stations = [float(row.get("s (m)") or 0.0) for row in rows]
    pj_values = [float(row.get("Pj (kN)") or 0.0) for row in rows]
    friction_values = [float(row.get("P after friction (kN)") or 0.0) for row in rows]
    after_values = [
        None
        if row.get("P after anchorage set (kN)") is None
        else float(row.get("P after anchorage set (kN)") or 0.0)
        for row in rows
    ]

    if any(value > 0.0 for value in pj_values):
        fig.add_trace(
            go.Scatter(
                x=stations,
                y=pj_values,
                mode="lines",
                name="Reference Pj",
                line={"width": 2.0, "dash": "dot"},
                hovertemplate="s=%{x:.3f} m<br>Pj=%{y:.2f} kN<extra></extra>",
            )
        )
    fig.add_trace(
        go.Scatter(
            x=stations,
            y=friction_values,
            mode="lines+markers",
            name="After Friction & Wobble",
            line={"width": 2.4},
            marker={"size": 6},
            hovertemplate="s=%{x:.3f} m<br>P=%{y:.2f} kN<extra></extra>",
        )
    )
    if any(value is not None for value in after_values):
        fig.add_trace(
            go.Scatter(
                x=stations,
                y=after_values,
                mode="lines+markers",
                name="After Anchorage Set",
                line={"width": 2.6},
                marker={"size": 6},
                hovertemplate="s=%{x:.3f} m<br>P=%{y:.2f} kN<extra></extra>",
            )
        )

    tendon_ends = [
        row for row in end_rows if str(row.get("Tendon ID") or "") == str(tendon_id)
    ]
    markers: list[tuple[float, str]] = []
    coupled_neutral = next(
        (
            float(row.get("Neutral point s (m)"))
            for row in tendon_ends
            if "BOTH-END SIMULTANEOUS COUPLED" in str(row.get("Interaction mode") or "")
            and row.get("Neutral point s (m)") is not None
        ),
        None,
    )
    if coupled_neutral is not None:
        markers.append((coupled_neutral, "Zero-displacement neutral station sₙ"))
    else:
        for row in tendon_ends:
            affected_raw = row.get("Affected length (m)")
            if affected_raw is None:
                continue
            affected = float(affected_raw)
            seat_end = str(row.get("Seating end") or "")
            if bool(row.get("Full tendon affected")):
                station = float(length_m) if seat_end == "Left" else 0.0
                label = "Full tendon affected to dead end"
            else:
                station = affected if seat_end == "Left" else max(float(length_m) - affected, 0.0)
                label = f"Anchor-set loss → 0 ({seat_end})"
            markers.append((station, label))
    for station, label in markers:
        fig.add_vline(
            x=station,
            line_width=1.2,
            line_dash="dash",
            annotation_text=label,
            annotation_position="top",
        )

    fig.update_layout(
        **_base_figure_layout(
            f"Tendon force profile — {tendon_id}",
            "Station s (m)",
            "Tendon force P (kN)",
            height=460,
        )
    )
    fig.update_xaxes(range=[0.0, max(float(length_m), 0.1)])
    plotted_forces = [
        value
        for value in [*pj_values, *friction_values, *after_values]
        if value is not None and isfinite(float(value))
    ]
    if plotted_forces:
        y_min = min(float(value) for value in plotted_forces)
        y_max = max(float(value) for value in plotted_forces)
        span = max(y_max - y_min, 0.0)
        magnitude = max(abs(y_min), abs(y_max), 1.0)
        margin = max(5.0, 0.08 * span, 0.005 * magnitude)
        if span <= 1.0e-9:
            margin = max(margin, 0.02 * magnitude)
        fig.update_yaxes(range=[y_min - margin, y_max + margin])
    return fig

