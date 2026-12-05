"""Explicit Analysis command. Study cache is separate from production results."""
import streamlit as st
from concrete_pmm_pro.analysis import slab_advisor118 as advisor

KEY='slab_shell55_advisor118_runtime_study'


def render(result):
    st.markdown('**Reinforcement design alternatives**')
    st.caption('Compare standard bar sizes and spacings using all retained concurrent forces. No automatic changes to your model.')
    signature=(advisor.VERSION,result['fingerprint'])
    if st.session_state.get(KEY,{}).get('signature')!=signature:
        st.session_state.pop(KEY,None)
    with st.expander('Find reinforcement alternatives · AASHTO 9th Edition',expanded=False):
        st.caption('Fixed outer cover, slab thickness, fy and concrete strength. Changes in transverse diameter shift the inner longitudinal mat depth. Catalogue spacings use 25 mm increments (50–300 mm). Current and prior spacing proposal are retained as references.')
        if st.button('Calculate reinforcement alternatives',key='slab_shell55_advisor118_calculate',type='primary'):
            bar=st.progress(0.,text='Checking reinforcement catalogue…')
            st.session_state.pop(KEY,None)
            try:
                study=advisor.search(result,st.session_state.get('section_parameters') or {},progress=lambda v,t:bar.progress(v,text=t))
                st.session_state[KEY]={'signature':signature,'study':study}
            except (ValueError,KeyError,ArithmeticError) as exc:st.warning('Alternative study unavailable: '+str(exc))
            finally:bar.empty()
        saved=st.session_state.get(KEY)
        if not saved:return
        study=saved['study'];t=advisor.table(study)
        st.caption(f"{len(t)} checked / screened alternatives · ranked by known checks then steel mass. REVIEW is not full deck acceptance.")
        from concrete_pmm_pro.ui.commercial import render_metric_cards
        current=study['trials'][0];numeric=[r for r in study['ranked'] if r['known_numeric_within_limits']]
        cards=[{'title':'Current · max known D/C','value':f"{current['max_dc']:.3f}",'detail':current['status'],'status':'danger' if current['max_dc']>1 else 'warning'}]
        if numeric:
            light=numeric[0];margin=min(numeric,key=lambda r:r['max_dc'])
            cards.extend([{'title':'Least steel · scoped study','value':f"{light['mass_kg_m2']:.2f} kg/m²",'detail':f"Trial {light['trial']} · D/C {light['max_dc']:.3f} · REVIEW",'status':'warning'},
                {'title':'Lowest known utilization','value':f"{margin['max_dc']:.3f}",'detail':f"Trial {margin['trial']} · {margin['mass_kg_m2']:.2f} kg/m² · REVIEW",'status':'warning'}])
        else:st.warning('No candidate meets all available numeric limits in this bounded study. Review the governing checks; do not apply a failed proposal.')
        render_metric_cards(cards)
        st.dataframe(t,hide_index=True,width='stretch',column_config={'Max known D/C':st.column_config.NumberColumn(format='%.3f'),'Steel kg/m²':st.column_config.NumberColumn(format='%.2f')})
        options=[r['trial'] for r in study['ranked']];lookup={r['trial']:r for r in study['ranked']}
        picked=st.selectbox('Inspect candidate',options,format_func=lambda k:lookup[k]['label'],key='slab_shell55_advisor118_selected_'+str(signature[1])[:16])
        r=lookup[picked]
        if 'summary' in r:
            mats=r['mats'].copy();mats['N–M field mat D/C']=r['field_mat_dc']
            st.dataframe(mats,hide_index=True,width='stretch')
            st.dataframe(r['summary'],hide_index=True,width='stretch')
            st.caption(f"Nominal N–M field governing source: {r['field_governor']}; minimum inner gap {r['gap_mm']:.1f} mm.")
        else:st.warning(r['reason'])
        st.caption(advisor.SCOPE)
        st.download_button('Download alternative comparison CSV',t.to_csv(index=False).encode('utf-8-sig'),file_name='Deck_Slab_Alternatives_REVIEW.csv',mime='text/csv',key='slab_shell55_advisor118_csv')
