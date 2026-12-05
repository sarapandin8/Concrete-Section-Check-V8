"""Optional inspector, using the already calculated nominal slab result only."""
import streamlit as st
import pandas as pd
from concrete_pmm_pro.analysis.slab_connections59 import INCLUDED, REASON, END_REASON
from concrete_pmm_pro.analysis.slab_code57 import source_check_ledger
from concrete_pmm_pro.visualization.slab_visual117 import (selection_element,source_records,default_record,record_label,mat_table,action_table,section_figure)
from concrete_pmm_pro.visualization.slab_print72 import export_config


def render(result,selected,case,token,event):
    st.markdown('**Inspect element / local reinforcement section**')
    st.caption('Click a centre marker on the plan or select an element below. All values are from one native corner/case/step; smoothed colours are never sampled.')
    ids=list(result['geometry'].elements)
    if not ids:return
    picked=selection_element(event,token,ids)
    element_key='slab117_element';context_key='slab117_context';event_key='slab117_last_pick';record_key='slab117_record';record_context='slab117_record_context'
    if st.session_state.get(context_key)!=token:
        st.session_state[context_key]=token;st.session_state[event_key]=None
        known=selected['Map D/C'].dropna() if 'Map D/C' in selected else pd.Series(dtype=float)
        st.session_state[element_key]=known.idxmax() if len(known) else ids[0]
        st.session_state[record_context]=None
    # Plot selection persists across reruns. Consume a new click only once;
    # subsequent manual selection must not be overwritten by the old event.
    if picked!=st.session_state.get(event_key):
        st.session_state[event_key]=picked
        if picked is not None:
            st.session_state[element_key]=picked
            st.session_state[record_context]=None
    if st.session_state.get(element_key) not in ids:st.session_state[element_key]=ids[0]
    element=st.selectbox('Element',ids,key=element_key)
    rows=source_records(result,element,case)
    if rows.empty:
        st.warning('No imported source records for this element and filter. No local design result can be inferred.');return
    envelope=selected.loc[element].copy() if element in selected.index else None
    if envelope is not None:envelope['AreaElem']=element
    default=default_record(rows,envelope)
    if envelope is not None:
        if envelope.get('Map incomplete',False):st.warning('Incomplete corner / case coverage — this local record is not a complete element check.')
        if envelope.get('Map excluded',False):st.warning('All records excluded from the nominal design envelope.')
        elif envelope.get('Map unresolved',False):st.warning('Element envelope requires review; individual numeric results do not resolve the missing checks.')
    options=[None,*rows.index.tolist()]
    ctx=(token,element)
    if st.session_state.get(record_context)!=ctx or st.session_state.get(record_key) not in options:
        st.session_state[record_context]=ctx;st.session_state[record_key]=default
    chosen=st.selectbox('Native corner / case / step',options,key=record_key,format_func=lambda i:'Select a source record' if i is None else record_label(rows.loc[i]))
    if chosen is None:return
    row=rows.loc[chosen]
    st.caption(f"{'Envelope source' if chosen==default else 'Selected source (not necessarily governing)'} · X={row['X (m)']:.3f} m · Y={row['Y (m)']:.3f} m · local h={row['Thickness (mm)']:.1f} mm · {result['code']}")
    if not row.get(INCLUDED,True):
        st.warning('EXCLUDED — forces are shown for traceability only; no nominal resistance is credited. '+str(row.get(REASON,''))+' '+str(row.get(END_REASON,'')))
    else:
        st.caption(f"Source status: {row['Status']} · Controlling known check: {row['Controlling check']} · Combined N–M–V: {row['Combined N–M–V status']}")
    try:st.plotly_chart(section_figure(result,row),width='stretch',key='slab117_local_section',config=export_config())
    except ValueError as exc:st.warning(str(exc))
    st.caption('Two local representative 1 m strips; thickness, bar diameter, spacing and depth are from stored inputs. Horizontal bar phase is illustrative; not a full-width section, anchorage drawing or strip integration.')
    st.dataframe(mat_table(result,row),hide_index=True,width='stretch',column_config={'D/C':st.column_config.NumberColumn(format='%.3f')})
    with st.expander('Concurrent source actions / check ledger',expanded=False):
        st.dataframe(action_table(row),hide_index=True,width='stretch')
        if row.get(INCLUDED,True):st.dataframe(source_check_ledger(row),hide_index=True,width='stretch')
        st.download_button('Download exact source record · CSV',row.to_frame().T.to_csv(index=False).encode('utf-8-sig'),file_name='Deck_Slab_Selected_Source.csv',mime='text/csv',key='slab117_csv')
    st.caption('N–M field preview only. Local geometry and record inspection do not establish combined N–M–V, detailing, fatigue, punching or SLS acceptance.')
