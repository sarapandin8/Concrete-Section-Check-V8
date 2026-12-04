"""Native crossbeam tendon figures shared by Sections and Word export.
Moved unchanged from crossbeam_pages; no Streamlit dependency or solver calls.
"""
from __future__ import annotations
from collections.abc import Mapping
from math import isfinite
from typing import Any
import plotly.graph_objects as go
from concrete_pmm_pro.crossbeam.section_library import canonical_section_definitions
from concrete_pmm_pro.crossbeam.tendon import section_context_records

def _finite_float(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return float(default)
    return number if isfinite(number) else float(default)


def _base_figure_layout(title: str, x_title: str, y_title: str, *, height: int = 480) -> dict[str, Any]:
    return {
        "title": {"text": title, "x": 0.5, "xanchor": "center", "font": {"size": 17}},
        "height": height,
        "margin": {"l": 72, "r": 36, "t": 70, "b": 64},
        "paper_bgcolor": "white",
        "plot_bgcolor": "white",
        "font": {"family": "Arial, sans-serif", "size": 12},
        "xaxis": {"title": x_title, "showgrid": True, "gridcolor": "#e7edf4", "zeroline": False},
        "yaxis": {"title": y_title, "showgrid": True, "gridcolor": "#e7edf4", "zeroline": False},
        "legend": {"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "center", "x": 0.5},
        "hovermode": "closest",
    }


def _segment_bands(fig: go.Figure, segment_rows: list[dict[str, Any]]) -> None:
    fills = {"Solid": "rgba(31,119,180,0.055)", "Hollow": "rgba(255,127,14,0.055)"}
    for row in segment_rows:
        fig.add_vrect(
            x0=row["x_start_m"],
            x1=row["x_end_m"],
            fillcolor=fills.get(row["Section role"], "rgba(120,120,120,0.035)"),
            opacity=1,
            line_width=0,
            layer="below",
            annotation_text=row["Segment"],
            annotation_position="top left",
        )


def _section_parameters_by_id(
    section_definitions: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    return {
        str(row.get("Section ID") or ""): dict(
            row.get("Parameters") if isinstance(row.get("Parameters"), Mapping) else {}
        )
        for row in canonical_section_definitions(section_definitions)
    }


def _plan_figure(
    points: list[dict[str, Any]],
    active_ids: list[str],
    segment_rows: list[dict[str, Any]],
    section_definitions: list[dict[str, Any]],
) -> go.Figure:
    fig = go.Figure()
    params_by_id = _section_parameters_by_id(section_definitions)
    widths: list[float] = []
    for row in segment_rows:
        params = params_by_id.get(str(row.get("Section ID") or ""), {})
        width = max(_finite_float(params.get("width_mm"), 2500.0), 1.0)
        widths.append(width)
        fig.add_shape(
            type="rect",
            x0=row["x_start_m"],
            x1=row["x_end_m"],
            y0=-0.5 * width,
            y1=0.5 * width,
            fillcolor="rgba(49,70,90,0.035)",
            line={"color": "#708396", "width": 1},
            layer="below",
        )
        fig.add_annotation(
            x=0.5 * (row["x_start_m"] + row["x_end_m"]),
            y=0.5 * width,
            text=f"{row['Segment']} · {row.get('Section ID', '')}",
            showarrow=False,
            yshift=10,
            font={"size": 9, "color": "#526577"},
        )
    for tendon_id in active_ids:
        rows = [row for row in points if row["Tendon ID"] == tendon_id]
        rows.sort(key=lambda row: row["s (m)"])
        if not rows:
            continue
        fig.add_trace(
            go.Scatter(
                x=[row["s (m)"] for row in rows],
                y=[row["x lateral (mm)"] for row in rows],
                mode="lines+markers",
                name=tendon_id,
                customdata=[[row["Point"], row["Curve role"]] for row in rows],
                hovertemplate="%{fullData.name}<br>s=%{x:.3f} m<br>x=%{y:.1f} mm<br>%{customdata[0]} · %{customdata[1]}<extra></extra>",
            )
        )
    fig.add_hline(y=0.0, line={"color": "#7b8794", "dash": "dot"}, annotation_text="Crossbeam CL")
    fig.update_layout(**_base_figure_layout("Tendon Plan", "Station s (m)", "Lateral position x (mm)", height=470))
    max_width = max(widths, default=2500.0)
    fig.update_yaxes(range=[-0.58 * max_width, 0.58 * max_width])
    return fig


def _profile_figure(
    points: list[dict[str, Any]],
    active_ids: list[str],
    segment_rows: list[dict[str, Any]],
    section_definitions: list[dict[str, Any]],
) -> go.Figure:
    fig = go.Figure()
    _segment_bands(fig, segment_rows)
    params_by_id = _section_parameters_by_id(section_definitions)
    centroid_by_id = {
        section_id: _finite_float(context.get("Centroid from top mm"), 0.0)
        for section_id, context in section_context_records(section_definitions).items()
    }
    heights: list[float] = []
    for index, segment in enumerate(segment_rows):
        section_id = str(segment.get("Section ID") or "")
        params = params_by_id.get(section_id, {})
        height = max(_finite_float(params.get("height_mm"), 1500.0), 1.0)
        centroid = _finite_float(centroid_by_id.get(section_id), 0.5 * height)
        heights.append(height)
        fig.add_trace(
            go.Scatter(
                x=[segment["x_start_m"], segment["x_end_m"]],
                y=[height, height],
                mode="lines",
                line={"color": "#31465a", "width": 1.4},
                name="Bottom surface by Section ID",
                legendgroup="section-bottom",
                showlegend=index == 0,
                hovertemplate=f"{segment['Segment']} · {section_id}<br>Bottom dtop={height:.1f} mm<extra></extra>",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=[segment["x_start_m"], segment["x_end_m"]],
                y=[centroid, centroid],
                mode="lines",
                line={"color": "#9b1c31", "width": 1.2, "dash": "dot"},
                name="Section centroid by Section ID",
                legendgroup="section-centroid",
                showlegend=index == 0,
                hovertemplate=f"{segment['Segment']} · {section_id}<br>Centroid dtop={centroid:.1f} mm<extra></extra>",
            )
        )
    for tendon_id in active_ids:
        rows = [row for row in points if row["Tendon ID"] == tendon_id]
        rows.sort(key=lambda row: row["s (m)"])
        if not rows:
            continue
        fig.add_trace(
            go.Scatter(
                x=[row["s (m)"] for row in rows],
                y=[row["dtop (mm)"] for row in rows],
                mode="lines+markers",
                name=tendon_id,
                customdata=[[row["Point"], row["Curve role"]] for row in rows],
                hovertemplate="%{fullData.name}<br>s=%{x:.3f} m<br>dtop=%{y:.1f} mm<br>%{customdata[0]} · %{customdata[1]}<extra></extra>",
            )
        )
    fig.add_hline(y=0.0, line={"color": "#31465a", "width": 1.4})
    fig.update_layout(
        **_base_figure_layout(
            "Tendon Elevation — s–dtop from Top Surface",
            "Station s (m)",
            "Depth from top dtop (mm)",
            height=560,
        )
    )
    fig.update_layout(
        title={
            "text": "Tendon Elevation — s–dtop from Top Surface",
            "x": 0.5,
            "xanchor": "center",
            "y": 0.985,
            "yanchor": "top",
            "font": {"size": 17, "color": "#071A33"},
        },
        margin={"l": 72, "r": 44, "t": 118, "b": 70},
        legend={
            "orientation": "h",
            "yanchor": "middle",
            "y": 0.875,
            "xanchor": "center",
            "x": 0.5,
            "bgcolor": "rgba(255,255,255,0.94)",
            "bordercolor": "#D7E0EA",
            "borderwidth": 1,
            "font": {"color": "#20364D", "size": 12},
        },
    )
    fig.add_annotation(
        x=1.0,
        y=0.805,
        xref="paper",
        yref="paper",
        text="Top surface · dtop = 0",
        showarrow=False,
        xanchor="right",
        yanchor="bottom",
        bgcolor="rgba(255,255,255,0.92)",
        bordercolor="#D7E0EA",
        borderwidth=1,
        font={"size": 10, "color": "#31465A"},
    )
    max_height = max(heights, default=1500.0)
    fig.update_yaxes(range=[max_height * 1.08, -max_height * 0.08], domain=[0.0, 0.78])
    return fig
