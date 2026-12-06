"""Display-only zero-capacity end closure for confirmed physical cut ends.

The calculated φMn(P), forces, ratios and statuses are never changed.
Endpoint zero is a drawing convention, not a strength result.
"""
from __future__ import annotations
import math
from copy import deepcopy
from .igird_uls_coverage108 import number

TOL = 1e-8
NOTE = "Physical cut ends: 0; dotted red connections are graphical, not calculated φMn. Sectional D/C is N/A at excluded cuts. Interior gaps and original CSI actions remain unchanged."


def close_cut_ends(fig, *, length):
    """Close each interior capacity path to 0/L using separately styled lines.

    Do not bridge missing interior stations. No closure at arbitrary supports.
    Caller must verify the physical cut axis before use.
    """
    length = number(length)
    meta = dict(fig.layout.meta or {})
    if length is None or length <= 0 or meta.get("cut_zero_plot133"):
        return fig
    import plotly.graph_objects as go
    originals, connections = [], []
    traces = [t for t in fig.data if str(t.name) == "φMn" and t.x is not None and t.y is not None]
    if not traces:
        return fig
    for trace in traces:
        x, y = list(trace.x), list(trace.y)
        if any(number(xx) is None or not -TOL <= float(xx) <= length + TOL for xx in x):
            continue
        if any(float(a) > float(b) for a,b in zip(x,x[1:])):
            continue
        original = {"case": str(trace.customdata[0][0]) if trace.customdata is not None and len(trace.customdata) else "",
                    "ends": []}
        for i,xx in enumerate(x):
            if abs(float(xx)) <= TOL or abs(float(xx)-length) <= TOL:
                original["ends"].append({"x_m":float(xx),"calculated_phiMn_kNm":number(y[i])})
                y[i] = None
        interior = [i for i,xx in enumerate(x) if TOL < float(xx) < length-TOL]
        for side, cut, j in (("Left",0.,interior[0] if interior else None),
                             ("Right",length,interior[-1] if interior else None)):
            # Connect only the nearest stored interior station; if unavailable
            # leave the gap open (an isolated zero marker still identifies cut).
            adjacent = j is not None and number(y[j]) is not None
            xx = [cut,float(x[j])] if adjacent else [cut]
            yy = [0.,float(y[j])] if adjacent else [0.]
            if side == "Right":
                xx.reverse();yy.reverse()
            connections.append({"side":side,"case":original["case"],"x":xx,"y":yy,"connected":adjacent})
        trace.y = y
        trace.connectgaps = False
        if sum(number(v) is not None for v in y) == 1:
            trace.mode = "lines+markers"
        originals.append(original)
    if not originals:
        return fig
    # Remove isolated *calculated* endpoint markers; retain interior markers and
    # all original demand/control/status markers. Never relabel raw check data.
    for trace in [t for t in fig.data if str(t.name) == "φMn stored point"]:
        if trace.x is None or trace.y is None: continue
        trace.y = [None if abs(float(xx)) <= TOL or abs(float(xx)-length)<=TOL else yy
                   for xx,yy in zip(trace.x,trace.y)]
    # Each terminal line is explicitly non-numeric evidence; plot values are
    # not passed into the station audit or any downstream design calculation.
    for i,c in enumerate(connections):
        fig.add_trace(go.Scatter(x=c["x"], y=c["y"], mode="lines+markers" if not c["connected"] else "lines",
            name="Cut-end closure (0)", legendgroup="cut-zero133", showlegend=i==0,
            line={"color":"#dc2626","width":2.2,"dash":"dot"},
            marker={"size":5,"color":"#dc2626","symbol":"circle-open"},
            connectgaps=False, hovertemplate="x=%{x:.4f} m<br>Graphical cut-end closure—not calculated resistance<extra></extra>"))
    # Visible endpoints even where the terminal connector is horizontal.
    fig.add_trace(go.Scatter(x=[0.,length],y=[0.,0.],mode="markers",name="Cut-end convention markers",
        legendgroup="cut-zero133",showlegend=False,marker={"size":7,"color":"#dc2626","symbol":"circle-open"},
        hovertemplate="x=%{x:.4f} m<br>Physical cut: graphical zero; no sectional D/C<extra></extra>"))
    display_coverage = deepcopy(meta.get("span_coverage"))
    if meta.get("physical_cut_excluded144") and display_coverage:
        # Endpoints are outside the calculated flexure domain, not missing results.
        for row in display_coverage.get("series", []):
            if row.get("series") != "Resistance":
                continue
            for idx in row.get("trace_indices", []):
                t = fig.data[idx]
                case = str(t.customdata[0][0]) if t.customdata is not None and len(t.customdata) else ""
                old = next((r for r in originals if r["case"] == case), None)
                if old is None:
                    continue
                absent = {e["x_m"] for e in old["ends"] if e["calculated_phiMn_kNm"] is None}
                row["missing_station_count"] = max(0, row["missing_station_count"] - len(absent))
                for c in connections:
                    if c["case"] != case or not c["connected"]:
                        continue
                    if c["side"] == "Left":
                        row.update(first_m=0., left_end_available=True)
                    elif c["side"] == "Right":
                        row.update(last_m=length, right_end_available=True)
    fig.update_layout(meta={**meta,"cut_zero_plot133":{"length_m":length,"original_ends":originals,
        "connections":connections,"note":NOTE,"original_span_coverage":deepcopy(meta.get("span_coverage")),
        "display_span_coverage":display_coverage if meta.get("physical_cut_excluded144") else None}})
    return fig
