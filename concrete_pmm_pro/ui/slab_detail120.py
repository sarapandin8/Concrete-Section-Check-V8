"""Explicit runtime-only detailing study, not a production design result."""
import streamlit as st
from concrete_pmm_pro.analysis import slab_detail120 as engine
from concrete_pmm_pro.visualization.slab_detail120 import figure
from concrete_pmm_pro.visualization.slab_print72 import export_config
KEY='slab_shell55_detail120_runtime_study'

def render(result,zoning,zoning_signature):
    st.markdown('#### Continuous reinforcement and cutoff review')
    st.caption('AASHTO LRFD 9th Edition · 5.10.8.1.2a / 5.10.8.2.1 · retain original grid and insert one supplemental bar per gap. No automatic model edits.')
    sig=(engine.VERSION,zoning_signature,tuple((z['start'],z['end'],tuple(z['steel'].spacing)) for z in zoning['zones']))
    if st.session_state.get(KEY,{}).get('signature')!=sig:st.session_state.pop(KEY,None)
    if st.button('Check continuous bars and extension quantity',key='slab_shell55_detail120_calculate'):
        st.session_state.pop(KEY,None)
        try:
            with st.spinner('Rechecking aligned reinforcement grids…'):
                d=engine.study(result,zoning,st.session_state.get('section_parameters') or {})
            st.session_state[KEY]={'signature':sig,'detail':d}
        except (ValueError,KeyError,ArithmeticError) as exc:st.warning('Detailing unavailable: '+str(exc))
    saved=st.session_state.get(KEY)
    if not saved:return
    d=saved['detail'];st.warning(d['status']+' — preliminary quantity, not approved cutoff detail.')
    from concrete_pmm_pro.ui.commercial import render_metric_cards
    diff=None if d['uniform_mass'] is None else d['detail_mass']-d['uniform_mass']
    render_metric_cards([{'title':'Uniform reference','value':f"{d['uniform_mass']:,.0f} kg" if d['uniform_mass'] is not None else "Unavailable",'detail':'Nominal','status':'warning'},
        {'title':'Continuous + supplemental','value':f"{d['detail_mass']:,.0f} kg",'detail':'Including trial cutoff extensions','status':'warning'},
        {'title':'Difference vs uniform','value':f'{diff:+,.0f} kg' if diff is not None else 'Unavailable','detail':'Negative = saving · no laps / waste','status':'warning'}])
    st.plotly_chart(figure(d),width='stretch',config=export_config(),key='slab_shell55_detail120_figure')
    st.caption('Shaded bands = theoretical design cores; line extents = trial supplemental bars. Lines represent groups, not individual bar counts.')
    if not d['schedule'].empty:
        st.dataframe(d['schedule'],hide_index=True,width='stretch')
        st.download_button('Download supplemental schedule CSV',d['schedule'].to_csv(index=False).encode('utf-8-sig'),file_name='Deck_Supplemental_REVIEW.csv',mime='text/csv',key='slab_shell55_detail120_csv')
    st.dataframe(d['checks'],hide_index=True,width='stretch')
    st.caption(engine.SCOPE)
