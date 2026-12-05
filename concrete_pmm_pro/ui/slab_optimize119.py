"""Explicit runtime-only zone study; never apply to the project."""
import streamlit as st
from concrete_pmm_pro.analysis import slab_optimize119 as engine
from concrete_pmm_pro.visualization.slab_optimize119 import figure
from concrete_pmm_pro.visualization.slab_print72 import export_config
KEY='slab_shell55_optimize119_runtime_study'


def render(result):
    with st.expander('Automatic longitudinal reinforcement zones · AASHTO 9th Edition',expanded=False):
        st.caption('Keep bar sizes and existing minimum reinforcement. Recheck all native concurrent forces in whole-element bands; compare to the least-steel uniform spacing in the same catalogue.')
        c=st.columns(3)
        target=c[0].number_input('Target known D/C',min_value=.5,max_value=1.,value=1.,step=.05,key='slab_shell55_opt119_target')
        length=c[1].number_input('Minimum zone length (m)',min_value=.5,max_value=30.,value=3.,step=.5,key='slab_shell55_opt119_length')
        count=c[2].number_input('Maximum zones',min_value=1,max_value=4,value=3,step=1,key='slab_shell55_opt119_count')
        sig=(engine.VERSION,result['fingerprint'],target,length,count)
        if st.session_state.get(KEY,{}).get('signature')!=sig:st.session_state.pop(KEY,None)
        if st.button('Calculate reinforcement zones',type='primary',key='slab_shell55_opt119_calculate'):
            st.session_state.pop('slab_shell55_detail120_runtime_study',None)
            st.session_state.pop(KEY,None);bar=st.progress(0.,text='Checking native element bands…')
            try:
                study=engine.search(result,st.session_state.get('section_parameters') or {},target=target,min_length=length,max_zones=count,progress=lambda v,t:bar.progress(v,text=t))
                st.session_state[KEY]={'signature':sig,'study':study}
            except (ValueError,KeyError,ArithmeticError) as exc:st.warning('Zoning unavailable: '+str(exc))
            finally:bar.empty()
        saved=st.session_state.get(KEY)
        if not saved:return
        s=saved['study'];st.caption(f"{s['bands']} elementary bands · {s['trials']} spacing layouts · {s['band_evaluations']} scoped evaluations")
        if not s['zones']:st.warning(s['status']+' — no complete candidate meets the numeric target.');st.caption(engine.SCOPE);return
        from concrete_pmm_pro.ui.commercial import render_metric_cards
        reduction=100*(1-s['zoned_mass']/s['uniform_mass'])
        render_metric_cards([{'title':'Uniform reference','value':f"{s['uniform_mass']:,.0f} kg",'detail':'Same catalogue · REVIEW','status':'warning'},
            {'title':'Zoned proposal','value':f"{s['zoned_mass']:,.0f} kg",'detail':f"{len(s['zones'])} zones · REVIEW",'status':'warning'},
            {'title':'Nominal steel saving','value':f'{reduction:.1f}%','detail':'Before laps / anchorage / waste','status':'warning'}])
        st.plotly_chart(figure(result,s),width='stretch',config=export_config(),key='slab_shell55_opt119_map')
        t=engine.table(s);st.dataframe(t,hide_index=True,width='stretch')
        st.warning('REVIEW REQUIRED — Zone boundaries are not bar cutoff locations. Verify extension, laps, anchorage, serviceability and local transfer before detailing.')
        st.caption(engine.SCOPE)
        st.download_button('Download zone schedule CSV',t.to_csv(index=False).encode('utf-8-sig'),file_name='Deck_Zones_REVIEW.csv',mime='text/csv',key='slab_shell55_opt119_csv')
        from concrete_pmm_pro.ui.slab_detail120 import render as render_detail
        render_detail(result,s,sig)
