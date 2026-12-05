"""Stirrup zone coverage and diagram-only one-sided transition samples."""
from __future__ import annotations
import math
import pandas as pd
from .igird_uls_coverage108 import number

EPS = 1e-6
ACTIONS = ("Mux","Vuy","Tu","Muy","Vux","Nu")


def intervals(zones, length):
    out=[]
    for row in zones.to_dict("records") if isinstance(zones,pd.DataFrame) else []:
        if row.get("Active") is not True: continue
        a,b=number(row.get("x_start_m")),number(row.get("x_end_m"))
        if a is not None and b is not None and 0 <= a < b <= length:
            out.append((a,b,str(row.get("Zone") or "Zone")))
    return sorted(out)


def gaps(zones, length):
    cursor=0.;out=[]
    for a,b,_ in intervals(zones,length):
        if a>cursor+1e-8: out.append((cursor,a))
        cursor=max(cursor,b)
    if cursor<length-1e-8: out.append((cursor,length))
    return out


def zone_diagram_demands(demands, zones, *, length):
    """Sample each valid zone edge on its own side, using bracketed actions.

    Diagram-only; no extrapolation, no added physical source row, no design
    acceptance. The existing solver must evaluate each added vector.
    """
    if demands.empty or not set(("Case Name","Station x (m)",*ACTIONS)).issubset(demands):
        return demands
    points=set()
    ranges=intervals(zones,length)
    # Ambiguous overlapping reinforcement schedules are not sampled.
    if any(a[1]>b[0]+1e-8 for a,b in zip(ranges,ranges[1:])): return demands
    for a,b,_ in ranges:
        eps=min(EPS,(b-a)/4)
        points.update([a+eps if a>0 else a,b-eps if b<length else b])
    additions=[]
    for case,group in demands.groupby("Case Name",sort=False):
        group=group.copy()
        group["Station x (m)"]=pd.to_numeric(group["Station x (m)"],errors="coerce")
        group=group[group["Station x (m)"].notna()]
        if any(len(g[list(ACTIONS)].drop_duplicates())>1 for _,g in group.groupby("Station x (m)")): continue
        group=group.drop_duplicates("Station x (m)").sort_values("Station x (m)")
        for x in sorted(points):
            if group["Station x (m)"].sub(x).abs().le(1e-8).any(): continue
            left=group[group["Station x (m)"]<x];right=group[group["Station x (m)"]>x]
            if left.empty or right.empty: continue
            a,b=left.iloc[-1],right.iloc[0]
            fraction=(x-float(a["Station x (m)"]))/(float(b["Station x (m)"])-float(a["Station x (m)"]))
            try: vals={k:float(a[k])+(float(b[k])-float(a[k]))*fraction for k in ACTIONS}
            except (ValueError,TypeError,KeyError):continue
            if not all(math.isfinite(v) for v in vals.values()):continue
            additions.append({**a.to_dict(),**vals,"Station x (m)":x,"Case Name":case,
                "Note":"Same-case bracketed actions at stirrup zone edge — diagram only",
                "__Zone sample":True,"__Geometry sample":False,"__Source row":"","__Shared CSI endpoint":False})
    if not additions: return demands
    combined=pd.concat([demands,pd.DataFrame(additions)],ignore_index=True)
    combined["Station x (m)"]=pd.to_numeric(combined["Station x (m)"],errors="coerce")
    return combined.sort_values(["Case Name","Station x (m)"],kind="stable")


def annotate_layout(fig,zones,*,length):
    """Explicit schedule boundaries and uncovered intervals, never φVn values."""
    from html import escape
    ranges=intervals(zones,length)
    missing=gaps(zones,length)
    fig.layout.shapes=tuple(s for s in fig.layout.shapes if s.name!="shear-zone133")
    fig.layout.annotations=tuple(a for a in fig.layout.annotations if a.name!="shear-zone133")
    for a,b in missing:
        fig.add_shape(name="shear-zone133",type="rect",xref="x",yref="paper",x0=a,x1=b,y0=0,y1=1,
            fillcolor="#f59e0b",opacity=.16,line_width=0,layer="below")
        fig.add_annotation(name="shear-zone133",xref="x",yref="paper",x=(a+b)/2,y=.93,
            text=f"NO ACTIVE STIRRUP ZONE<br>{a:g}–{b:g} m",showarrow=False,font={"size":10,"color":"#92400e"},
            bgcolor="rgba(255,251,235,.9)")
    for x in sorted({v for a,b,_ in ranges for v in (a,b) if 0<v<length}):
        fig.add_shape(name="shear-zone133",type="line",xref="x",yref="paper",x0=x,x1=x,y0=0,y1=1,
            line={"dash":"dot","width":1,"color":"#94a3b8"},layer="below")
    fig.update_layout(meta={**dict(fig.layout.meta or {}),"shear_layout133":{"zones":ranges,"gaps":missing}})
    return fig
