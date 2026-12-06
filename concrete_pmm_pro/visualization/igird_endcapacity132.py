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
CUT_FLAG = "Physical cut excluded"


def cut_mask(frame):
    """Explicit solver flag only; never infer exclusion from rounded labels."""
    if not isinstance(frame, pd.DataFrame):
        return pd.Series(dtype=bool)
    return frame.get(CUT_FLAG, pd.Series(False, index=frame.index)).eq(True).fillna(False)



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
        if not result.empty and cut_mask(result).all():
            status = "NOT APPLICABLE — physical cut"
        elif exceeded or raw_failed:
            status = "FAIL — stored check"
        elif not audit["expected"] or counts.get("MISSING RESULT") or counts.get("AMBIGUOUS RESULT") or counts.get("UNAVAILABLE"):
            status = "BLOCKED — incomplete resistance"
        else:
            status = "REVIEW — end-region acceptance open"
        output.append({"End": side, "x (m)": x, "Original rows": audit["expected"],
            "Numeric φMn": counts.get("NUMERIC", 0), "Unavailable": counts.get("UNAVAILABLE", 0),
            "Missing": counts.get("MISSING RESULT", 0), "Ambiguous": counts.get("AMBIGUOUS RESULT", 0),
            "No equilibrium": no_equilibrium, "Strength exceeded": exceeded,
            "Raw failed rows": raw_failed, "Excluded rows": int(cut_mask(result).sum()), "End-region status": status})
    return pd.DataFrame(output)


def annotate_end_review(fig, table):
    """Retain cut-end review in the figure audit and keep the plot clear."""
    if table.empty:
        return fig
    ends = table["x (m)"].tolist()
    fig.layout.annotations = tuple(
        item for item in fig.layout.annotations
        if item.name != "physical-cut-review132" and not (
            item.name == "flexure_unavailable_label"
            and any(abs(item.x - end) <= TOL for end in ends)
        )
    )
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
    if isinstance(frame, pd.DataFrame):
        frame = frame.loc[~cut_mask(frame)]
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
    elif check["status"] == "PASS" and gate == "PASS" and section.get("Be_strength_verified") and (not separate_ends or cut_mask(frame).any()):
        overall = "PASS"
    else:
        overall = "REVIEW" if bundle else state_label
    if source is not None and bundle and length is not None and not section.get("error") and not cut_mask(frame).any():
        ends_audit = endpoint_review(source, frame, length=length)
        if ends_audit["End-region status"].str.startswith("FAIL").any():
            overall = "FAIL"
        elif overall == "PASS":
            # No independent end-region strength acceptance was calculated.
            overall = "REVIEW"
    return {"Girder": name, "Result state": state_label, "Overall": overall,
        "Section": check["status"], "Cut ends": "N/A — physical cut" if cut_mask(frame).any() else "SEPARATE REVIEW" if separate_ends else "INCLUDED",
        "Interface": gate, "Max available D/C": ratio_text(check["ratio"]),
        "Strength exceeded": check["exceeded"], "Resistance unavailable": check["unavailable"],
        "Rows requiring review": check["review"]}


