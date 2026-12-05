"""Compact shared input review; explicit adoption only, no solver dispatch."""
from __future__ import annotations
import streamlit as st
from concrete_pmm_pro.analysis import igird_modelsync109 as sync


def render(span, *, declarations=False, scope='analysis'):
    s=st.session_state
    if s.get('section_preset_key')!='parametric_i_girder':return
    if s.get('igird_template_zone_resize133'):
        st.info(s['igird_template_zone_resize133'])
    report=sync.audit(s,span)
    if not report['issues'] and not declarations:return
    if report['issues']:
        st.warning('I-Girder input coverage — REVIEW REQUIRED. '+ ' '.join(report['issues']))
    with st.expander('Full-span reinforcement / development review', expanded=bool(report['issues'])):
        if report['proposal'] is not None or report['deck_proposal'] is not None:
            st.caption('Suggested layout only. Apply only if these coordinates match the actual drawing. No load station, bar size, spacing or strand sleeve length changes.')
            if report['deck_proposal'] is not None:
                st.caption(f'Deck top and bottom: proposed 0–{span:g} m; continuity/anchorage confirmations reset for review.')
                if st.button('Adopt full-span deck bar coordinates',key=f'igird_modelsync109_{scope}_deck'):
                    sync.adopt_layout(s,span,deck=True);st.rerun();return
            if report['proposal'] is not None:
                st.dataframe(report['proposal'][['Zone','x_start_m','x_end_m','Spacing_mm']] if 'Spacing_mm' in report['proposal'] else report['proposal'],hide_index=True,use_container_width=True)
                if st.button('Adopt proposed shear / torsion zone coordinates',key=f'igird_modelsync109_{scope}_zones'):
                    sync.adopt_layout(s,span,shear=True);st.rerun();return
        if declarations:
            st.markdown('**Shared precast ordinary-bar evidence — Flexure / Shear / Torsion**')
            st.caption('Confirm actual cut-end anchorage, not bearing anchorage alone. Deck layers remain separate. Conflicting saved flags receive no positive credit.')
            flags=sync.shared_flags(s)
            with st.form('igird_modelsync109_decl_form'):
                selected={}
                for a,label in zip((a for a,b in sync.PAIRS),('Full-span ordinary-bar continuity verified','Left physical cut-end full strength verified','Right physical cut-end full strength verified')):
                    selected[a]=st.checkbox(label,value=flags[a],key='igird_modelsync109_decl_'+a)
                reference=st.text_input('Drawing / calculation reference',key='igird_modelsync109_decl_reference')
                submit=st.form_submit_button('Apply shared development declarations')
            if submit:
                try:sync.reconcile(s,selected,reference)
                except ValueError as exc:st.error(str(exc))
                else:st.rerun();return
