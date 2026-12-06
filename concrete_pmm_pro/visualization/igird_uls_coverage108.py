"""Read-only ULS source coverage. Never infer resistance or alter a design row."""
from collections import Counter, defaultdict
import math
import pandas as pd


def number(v):
    try:
        v = float(str(v).replace(' m',''))
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def result_stations(frame):
    """Prefer exact stored calculation/source coordinates to rounded display labels."""
    x = pd.Series(float('nan'), index=frame.index, dtype=float)
    for name in ('Station x (m)', 'Source station x (m)', 'Governing x'):
        if name in frame:
            candidate = frame[name].map(number).astype(float)
            x = x.fillna(candidate)
    return x


def native_source(frame):
    from concrete_pmm_pro.io.girder_csi_import import SOURCE_TAG
    return isinstance(frame,pd.DataFrame) and 'Note' in frame and frame['Note'].map(lambda s: isinstance(s,str) and SOURCE_TAG in s).any()


def gap_rows(source, plotted, *, metric):
    """Add only NaN chart placeholders for absent exact case/station rows.

    Source occurrence/face is encoded in Case Name. Never borrow a value from
    another occurrence. A rounded legacy label is not proof of an exact row.
    Existing stored rows (including unavailable ones) remain untouched.
    """
    if not isinstance(source,pd.DataFrame) or source.empty or not {'Case Name','Station x (m)'}.issubset(source):
        return plotted
    if not {'Case','__x_m',metric}.issubset(plotted):
        return plotted
    known=defaultdict(list)
    for _,row in plotted.iterrows():
        x=number(row['__x_m'])
        if x is not None: known[str(row['Case'])].append(x)
    added=[]
    for _,row in source.iterrows():
        x=number(row['Station x (m)']); case=str(row['Case Name'])
        if x is None or any(abs(x-v)<=1e-8 for v in known[case]): continue
        added.append({'Case':case,'__x_m':x,metric:float('nan'), 'Notes':'No stored resistance row for this source station.', '__coverage_gap':True})
        known[case].append(x)
    if not added: return plotted
    return pd.concat([plotted,pd.DataFrame(added)],ignore_index=True,sort=False)


def source_audit(source, checked, *, check):
    """Count original rows independently of supplemental diagram stations."""
    from concrete_pmm_pro.io.girder_csi_import import source_info
    if not isinstance(source,pd.DataFrame) or not {'Case Name','Station x (m)'}.issubset(source): return None
    checked=checked if isinstance(checked,pd.DataFrame) else pd.DataFrame()
    metric={'Flexure':'Capacity kN-m','Shear':'φVn kN','Torsion':'φTn kN-m','Shear + Torsion':'Overall D/C value'}.get(check)
    if metric is None: return None
    results=defaultdict(list)
    for (_,r),x in zip(checked.iterrows(),result_stations(checked)):
        if number(x) is None: continue
        # Supplemental rows do not prove that an original load row was checked.
        kind=str(r.get('Station type', 'LOAD STATION')).upper()
        if kind not in ('LOAD STATION','NAN','NONE','<NA>',''): continue
        results[str(r.get('Case'))].append((float(x),r))
    records=[]
    source_keys=Counter((str(r['Case Name']),number(r['Station x (m)'])) for _,r in source.iterrows())
    for _,r in source.iterrows():
        case=str(r['Case Name']); x=number(r['Station x (m)'])
        note=r.get('Note'); meta=source_info(r) if isinstance(note,str) else None
        meta=meta if isinstance(meta,dict) else {}
        matches=[v for xx,v in results[case] if x is not None and abs(x-xx)<=1e-8]
        rid=number(meta.get('row'))
        if rid is not None:
            matches=[v for v in matches if number(v.get('Source Excel row')) in (None,rid)]
        status='MISSING RESULT' if not matches else 'AMBIGUOUS RESULT' if len(matches)!=1 else 'NUMERIC' if number(matches[0].get(metric)) is not None else 'UNAVAILABLE'
        if source_keys[(case,x)]>1 and (rid is None or any(number(v.get('Source Excel row')) is None for v in matches)):
            status='AMBIGUOUS RESULT'
        value=matches[0] if len(matches)==1 else {}
        if status=='UNAVAILABLE' and check=='Flexure' and value.get('Physical cut excluded') is True:
            status='EXCLUDED CUT'
        if status=='UNAVAILABLE' and check=='Torsion':
            tu=number(r.get('Tu')); threshold=number(value.get('Threshold kN-m'))
            if tu is not None and ((str(value.get('Threshold status'))=='BELOW THRESHOLD' and threshold is not None and threshold>0 and abs(tu)<=threshold+1e-9) or (str(value.get('Transverse status'))=='NO DEMAND' and abs(tu)<=1e-9)):
                status='SCREENED'
        records.append({'case':case,'x_m':x,'excel_row':rid,'coverage':status,'stored_status':str(value.get('Status','')),'numerical_status':str(value.get('Numerical status','')),'reason':str(value.get('Notes',''))})
    counts=dict(Counter(r['coverage'] for r in records))
    return {'check':check,'expected':len(records),'counts':counts,'issues':[r for r in records if r['coverage'] not in ('NUMERIC','SCREENED','EXCLUDED CUT')]}


def audit_caption(audit):
    if not audit: return ''
    counts=audit['counts']; summary=f"Source rows: {counts.get('NUMERIC',0)}/{audit['expected']} numeric"
    for key,label in [('EXCLUDED CUT','physical cuts excluded'),('SCREENED','screened'),('UNAVAILABLE','unavailable'),('MISSING RESULT','missing'),('AMBIGUOUS RESULT','ambiguous')]:
        if counts.get(key): summary+=f" · {counts[key]} {label}"
    return summary + '. Numeric coverage is not design acceptance.'


def attach_audit(fig,source,checked,*,check):
    audit=source_audit(source,checked,check=check)
    if audit: fig.update_layout(meta={**dict(fig.layout.meta or {}),'uls_source_coverage108':audit})
    return fig


def render_audit(fig):
    import streamlit as st
    audit=(fig.layout.meta or {}).get('uls_source_coverage108')
    if not audit: return
    (st.warning if audit['issues'] else st.caption)(audit_caption(audit))
    if audit['issues']:
        with st.expander('Source station coverage / unresolved checks', expanded=False):
            st.dataframe(pd.DataFrame(audit['issues']),hide_index=True,use_container_width=True)
