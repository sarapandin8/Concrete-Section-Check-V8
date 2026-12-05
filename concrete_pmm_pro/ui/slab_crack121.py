"""Analysis-only service screen; no production result or project writes."""
import hashlib
import pandas as pd
import streamlit as st
from concrete_pmm_pro.analysis import slab_crack121 as engine
from concrete_pmm_pro.io.slab_shell_import import current_package
from concrete_pmm_pro.ui.slab_advisor118 import KEY as ADVISOR_KEY

KEY='slab_shell55_crack121_runtime_study'
PREFIX='slab_shell55_crack121_'


def render(result):
    with st.expander('Service crack control · AASHTO 5.6.7',expanded=False):
        st.caption('Separate applicable Service limit-state combinations from the SAME CSI mesh. All native top-slab corners are checked, including ULS-excluded points. No ULS scaling or peak removal.')
        upload=st.file_uploader('Service — Element Forces - Area Shells.xlsx',type=['xlsx'],key=PREFIX+'upload')
        exposure=st.selectbox('Exposure class', [2,1],format_func=lambda x:f'Class {x} · γe = '+('0.75' if x==2 else '1.00'),key=PREFIX+'exposure')
        declared=st.checkbox('Service combinations and geometry verified; conventional RC design (not empirical deck design). Exposure class is appropriate for the project.',key=PREFIX+'basis')
        study=st.session_state.get(ADVISOR_KEY,{})
        candidates=[]; baseline_dc=None
        from concrete_pmm_pro.analysis.slab_advisor118 import VERSION
        if study.get('signature')==(VERSION,result['fingerprint']):
            baseline_dc=study['study']['trials'][0]['max_dc']
            candidates=[(r['label']+f" · Trial {r['trial']}",r['steel'],r['max_dc']) for r in study['study']['ranked'] if r['trial'] and r['known_numeric_within_limits']][:3]
        payload=upload.getvalue() if upload else None
        sig=(engine.VERSION,result['fingerprint'],hashlib.sha256(payload).hexdigest() if payload else None,exposure,declared,tuple((l,tuple(s.diameter),tuple(s.spacing),d) for l,s,d in candidates))
        if st.session_state.get(KEY,{}).get('signature')!=sig:st.session_state.pop(KEY,None)
        if st.button('Calculate Service crack control',key=PREFIX+'calculate',disabled=not (upload and declared)):
            st.session_state.pop(KEY,None)
            try:
                with st.spinner('Checking native service forces and cracked section equilibrium…'):
                    rows,coverage=engine.service_rows(current_package(st.session_state),payload,upload.name)
                    if len(rows)*(1+len(candidates))>40000:raise ValueError('Study exceeds 40,000 source-row evaluations; split the design study into smaller verified model packages or reduce alternatives.')
                    checks=engine.compare(result,rows,coverage,st.session_state.get('section_parameters') or {},exposure=exposure,candidates=candidates,baseline_uls_dc=baseline_dc)
                st.session_state[KEY]={'signature':sig,'checks':checks,'coverage':coverage}
            except (ValueError,KeyError,TypeError,ArithmeticError) as exc:st.warning('Service study unavailable: '+str(exc))
        from concrete_pmm_pro.ui.slab_integrated122 import render as render_integrated
        render_integrated(result,upload,exposure,declared)
        saved=st.session_state.get(KEY)
        if not saved:return
        st.dataframe(saved['coverage'],hide_index=True,width='stretch')
        if saved['coverage']['Missing corners'].gt(0).any():st.warning('Incomplete service corner coverage — no complete acceptance.')
        table=pd.DataFrame([{'Alternative':r['label'],'ULS known D/C':r['uls_dc'],'Service known D/C':r['result']['max_dc'] if r['result'] else None,'Status':r['status']} for r in saved['checks']])
        st.dataframe(table,hide_index=True,width='stretch')
        i=st.selectbox('Inspect service alternative',list(range(len(saved['checks']))),format_func=lambda i:saved['checks'][i]['label'],key=PREFIX+'selected_'+hashlib.sha256(str(sig).encode()).hexdigest()[:12])
        q=saved['checks'][i]['result']
        if q is None:return
        st.caption(f"Ec = {q['ec']:,.0f} MPa · fr = {q['fr']:.3f} MPa · tensile trigger = {0.8*q['fr']:.3f} MPa")
        st.warning(q['status']+' — directional screen, not durability / deck approval.')
        rows=q['rows'];g=rows.loc[rows.groupby('Mat',sort=False)['D/C'].idxmax()]
        st.dataframe(g[['Mat','OutputCase','AreaElem','Joint','fss (MPa)','fss limit (MPa)','Spacing (mm)','Crack spacing max (mm)','D/C','Status']],hide_index=True,width='stretch')
        gov=q['governor']
        if gov['Stress D/C']>1:st.info('Steel stress governs: trial smaller spacing or larger steel area and recalculate ULS + Service. Do not cap the computed stress.')
        elif gov['Crack spacing D/C']>1:st.info('Crack spacing governs: trial closer bar spacing, then recalculate steel stress and clearance. Do not reduce cover without an approved basis.')
        elif gov['General spacing D/C']>1 or (pd.notna(gov['Clear spacing D/C']) and gov['Clear spacing D/C']>1):st.info('Detailing spacing governs: review the bar grid and minimum clear spacing.')
        else:st.caption('Review excluded mechanisms and owner requirements before acceptance.')
        from concrete_pmm_pro.visualization.slab_crack121 import figure
        fig=figure(q)
        st.plotly_chart(fig,width='stretch',key=PREFIX+'chart')
        if (g['D/C']==float('inf')).any():st.error('One or more spacing limits are nonpositive; infinite D/C shown in table, not plotted as zero.')
        with st.expander('Calculation trace / Equations',expanded=False):
            st.latex(r'f_{ss}\leq0.6 f_y,\quad s\leq\frac{122588.8\gamma_e}{\beta_s f_{ss}}-2d_c')
            st.latex(r'\beta_s=1+\frac{d_c}{0.7(h-d_c)}')
            st.caption('MPa, mm · 700 ksi·in converted to MPa·mm. Actual dc to bar centre; no cover reduction. Cracked elastic axial/moment equilibrium includes simultaneous axial force.')
            st.dataframe(pd.DataFrame([q['governor']]),hide_index=True,width='stretch')
        st.download_button('Download service trace CSV',rows.to_csv(index=False).encode('utf-8-sig'),file_name='Deck_Service_Crack_REVIEW.csv',mime='text/csv',key=PREFIX+'csv')
        st.caption(engine.SCOPE)
