"""Explicit stored-evidence Word supplement; no solver invocation."""
import streamlit as st
from .file_save150 import render_save_as, DOCX_MIME
from concrete_pmm_pro.reporting import slab_report123 as report
from concrete_pmm_pro.analysis.slab_review68 import RESULT_KEY


def render(state):
    if state.get(RESULT_KEY) is None and state.get(report.KEY) is None:return
    with st.expander('Deck Slab — integrated design review (Word)',expanded=False):
        st.caption('Separate compact supplement from the last calculated ULS / Service study. No analysis is rerun. All alternatives remain REVIEW or FAIL.')
        current=report.current(state)
        if current is None:
            state.pop(report.ARTIFACT,None)
            st.warning('No current integrated Deck study. Calculate Top slab and Find integrated design alternatives in Analysis first.')
            return
        r,saved=current
        # The report artifact is bound to actual stored evidence and project name.
        project=str(state.get('project_name') or 'Project not recorded')
        sig=report.artifact_signature(r,saved,project)
        if state.get(report.ARTIFACT,{}).get('signature')!=sig:state.pop(report.ARTIFACT,None)
        if st.button('Prepare Deck Slab Word review',key='slab_shell55_report123_prepare'):
            state.pop(report.ARTIFACT,None)
            try:
                with st.spinner('Preparing stored tables and figures…'):
                    data=report.build(r,saved,project=project)
                if report.artifact_signature(r,saved,project)!=sig:raise ValueError('Evidence changed during export; prepare again.')
                state[report.ARTIFACT]={'signature':sig,'bytes':data}
            except Exception as exc:st.error('Deck Word review unavailable: '+str(exc))
        if report.ARTIFACT in state:
            render_save_as(state[report.ARTIFACT]['bytes'], filename='Deck_Slab_Design_REVIEW.docx',
                mime=DOCX_MIME, key='slab_word_save_as150', label='Save Deck Slab Word Review As…',
                picker_id='csp-slab-review', cache=state[report.ARTIFACT], cache_key='_slab_save151')
            st.download_button('Download Deck Slab Word review',state[report.ARTIFACT]['bytes'],file_name='Deck_Slab_Design_REVIEW.docx',mime='application/vnd.openxmlformats-officedocument.wordprocessingml.document',key='slab_shell55_report123_download')
