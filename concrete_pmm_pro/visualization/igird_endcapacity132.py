"""Stored physical-cut review, not an end-region resistance calculation.

No synthetic station, force, capacity, confirmation or result-cache write.
Only exact native endpoint rows qualify; supplemental plot points do not.
"""
from __future__ import annotations

import math
import pandas as pd
from .igird_uls_coverage108 import number, source_audit
from concrete_pmm_pro.ui.igird_case_review import ratio_text

TOL = 1e-8


def endpoint_review(source, checked, *, length):
    """Independent coverage at 0/L for a caller-verified physical cut axis."""
    length = number(length)
    if length is None or length <= 0:
        raise ValueError("Positive physical member length required.")
    source = source if isinstance(source, pd.DataFrame) else pd.DataFrame()
    checked = checked if isinstance(checked, pd.DataFrame) else pd.DataFrame()
    sx = pd.to_numeric(source.get("Station x (m)", pd.Series(index=source.index, dtype=float)), errors="coerce")
    cx = pd.Series(float("nan"), index=checked.index, dtype=float)
    for name in ("Station x (m)", "Source station x (m)"):
        if name in checked:
            cx = cx.fillna(checked[name].map(number).astype(float))
    output = []
    for side, x in (("Left", 0.), ("Right", length)):
        raw = source.loc[sx.sub(x).abs().le(TOL)]
        result = checked.loc[cx.sub(x).abs().le(TOL)]
        # Exclude diagram-only rows from both status and numeric evidence.
        if "Station type" in result:
            result = result.loc[result["Station type"].astype(str).str.upper().isin(
                ["LOAD STATION", "NAN", "NONE", "<NA>", ""])]
        audit = source_audit(raw, result, check="Flexure") or {"expected": 0, "counts": {}, "issues": []}
        counts = audit["counts"]
        capacity = pd.to_numeric(result.get("Capacity kN-m", pd.Series(index=result.index, dtype=float)), errors="coerce")
        ratio = pd.to_numeric(result.get("Utilization value", pd.Series(index=result.index, dtype=float)), errors="coerce")
        finite = capacity.map(lambda v: pd.notna(v) and math.isfinite(float(v)))
        numerical = result.get("Numerical status", pd.Series("", index=result.index)).astype(str)
        statuses = result.get("Status", pd.Series("", index=result.index)).astype(str)
        exceeded = int((finite & (ratio.gt(1 + 1e-9) | numerical.eq("FAIL"))).sum())
        raw_failed = int((statuses.isin(["FAIL", "NO EQUILIBRIUM"]) | numerical.isin(["FAIL", "NO EQUILIBRIUM"])).sum())
        no_equilibrium = int(numerical.eq("NO EQUILIBRIUM").sum())
        if exceeded or raw_failed:
            status = "FAIL — stored check"
        elif not audit["expected"] or counts.get("MISSING RESULT") or counts.get("AMBIGUOUS RESULT") or counts.get("UNAVAILABLE"):
            status = "BLOCKED — incomplete resistance"
        else:
            status = "REVIEW — end-region acceptance open"
        output.append({"End": side, "x (m)": x, "Original rows": audit["expected"],
            "Numeric φMn": counts.get("NUMERIC", 0), "Unavailable": counts.get("UNAVAILABLE", 0),
            "Missing": counts.get("MISSING RESULT", 0), "Ambiguous": counts.get("AMBIGUOUS RESULT", 0),
            "No equilibrium": no_equilibrium, "Strength exceeded": exceeded,
            "Raw failed rows": raw_failed, "End-region status": status})
    return pd.DataFrame(output)


def annotate_end_review(fig, table):
    """Put end status above the plot, never on the numeric ordinate."""
    from html import escape
    if table.empty:
        return fig
    # Do not duplicate existing unavailable / control markers or imply zero.
    fig.layout.annotations = tuple(a for a in fig.layout.annotations if a.name != "physical-cut-review132")
    for row in table.to_dict("records"):
        x = row["x (m)"]
        incomplete = row["Original rows"] == 0 or row["Unavailable"] or row["Missing"] or row["Ambiguous"]
        label = "CUT · FAIL" if row["Raw failed rows"] or row["Strength exceeded"] else "CUT · BLOCKED" if incomplete else "CUT · REVIEW"
        hover = (f'{row["End"]} physical cut x={x:g} m<br>{escape(row["End-region status"])}'
                 f'<br>Numeric source rows: {row["Numeric φMn"]}/{row["Original rows"]}'
                 '<br>End-region acceptance remains open; no synthetic φMn.')
        fig.add_annotation(name="physical-cut-review132", x=x, y=1.02, xref="x", yref="paper",
            xanchor="left" if row["End"] == "Left" else "right", yanchor="bottom",
            text=label, showarrow=False, font={"size": 10, "color": "#b91c1c" if label != "CUT · REVIEW" else "#775927"},
            bgcolor="rgba(248,250,252,.95)", borderpad=3, hovertext=hover)
    fig.update_layout(meta={**dict(fig.layout.meta or {}), "physical_cut_review132": table.to_dict("records")})
    return fig


def assessment_frames(frame, *, length, separate_ends=False):
    """Review scope only. All original calculated rows remain in the bundle."""
    if frame is None or frame.empty:
        empty = pd.DataFrame() if frame is None else frame.copy()
        return empty, empty.copy()
    xs = pd.to_numeric(frame["Station x (m)"], errors="coerce")
    ends = xs.abs().le(TOL) | xs.sub(length).abs().le(TOL)
    return (frame.loc[~ends].copy() if separate_ends else frame.copy(), frame.loc[ends].copy())


def decision(frame):
    """Separate unavailable resistance from actual exceedances; keep raw FAIL."""
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        return {"status": "NOT CALCULATED", "exceeded": 0, "unavailable": 0,
                "review": 0, "ratio": float("nan")}
    cap = pd.to_numeric(frame.get("Capacity kN-m", pd.Series(index=frame.index, dtype=float)), errors="coerce")
    dc = pd.to_numeric(frame.get("Utilization value", pd.Series(index=frame.index, dtype=float)), errors="coerce")
    available = cap.map(lambda v: pd.notna(v) and math.isfinite(float(v)))
    statuses = frame.get("Status", pd.Series("REVIEW", index=frame.index)).astype(str)
    numerical = frame.get("Numerical status", statuses).astype(str)
    failed = statuses.isin(["FAIL", "NO EQUILIBRIUM"]) | numerical.isin(["FAIL", "NO EQUILIBRIUM"]) | (available & dc.gt(1 + 1e-9))
    status = "FAIL" if failed.any() else "PASS" if statuses.eq("PASS").all() and available.all() else "REVIEW"
    ratios = dc[available & dc.notna()]
    return {"status": status, "exceeded": int((available & dc.gt(1 + 1e-9)).sum()),
        "unavailable": int((~available).sum()), "review": int((~statuses.isin(["PASS", "FAIL"])).sum()),
        "ratio": float(ratios.max()) if not ratios.empty else float("nan")}


def summary_row(name, bundle, *, state_label="CURRENT", length=None, separate_ends=False, source=None):
    section = bundle.get("section", {}) if bundle else {}
    frame = section.get("flexure_preview_df")
    assessed, _ = assessment_frames(frame, length=length, separate_ends=separate_ends) if length is not None else (frame, pd.DataFrame())
    check = decision(assessed)
    interface = bundle.get("interface", {}) if bundle else {}
    gate = str(interface.get("interface_status", "NOT CALCULATED"))
    if section.get("error"):
        overall = "INCOMPLETE"
    elif decision(frame)["status"] == "FAIL" or gate == "FAIL":
        overall = "FAIL"
    elif check["status"] == "PASS" and gate == "PASS" and section.get("Be_strength_verified") and not separate_ends:
        overall = "PASS"
    else:
        overall = "REVIEW" if bundle else state_label
    if source is not None and bundle and length is not None and not section.get("error"):
        ends_audit = endpoint_review(source, frame, length=length)
        if ends_audit["End-region status"].str.startswith("FAIL").any():
            overall = "FAIL"
        elif overall == "PASS":
            # No independent end-region strength acceptance was calculated.
            overall = "REVIEW"
    return {"Girder": name, "Result state": state_label, "Overall": overall,
        "Section": check["status"], "Cut ends": "SEPARATE REVIEW" if separate_ends else "INCLUDED",
        "Interface": gate, "Max available D/C": ratio_text(check["ratio"]),
        "Strength exceeded": check["exceeded"], "Resistance unavailable": check["unavailable"],
        "Rows requiring review": check["review"]}


