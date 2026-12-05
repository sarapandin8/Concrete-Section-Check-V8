"""Runtime-only integrated advisor, uses the existing service import controls."""
import hashlib
import streamlit as st
import pandas as pd
from concrete_pmm_pro.analysis import slab_integrated122 as e, slab_optimize119 as z
from concrete_pmm_pro.io.slab_shell_import import current_package
from concrete_pmm_pro.analysis.slab_crack121 import service_rows
from concrete_pmm_pro.analysis.slab_decision126 import options
from concrete_pmm_pro.analysis.slab_code127 import diagnose
from concrete_pmm_pro.analysis import slab_detailopt129 as build
from concrete_pmm_pro.ui.slab_optimize119 import KEY as ZKEY
KEY='slab_shell55_integrated122_runtime_study'
P='slab_shell55_integrated122_'

def render(result,upload,exposure,declared):
    st.markdown('**Integrated reinforcement advisor · ULS + Service + detailing**')
    st.caption('Uses the same Service file above. Searches both strength- and crack-control-driven trials. Straight development length is a requirement, not verified anchorage.')
    target=st.number_input('Joint target D/C',min_value=.5,max_value=1.,value=1.,step=.05,key=P+'target')
    with st.expander('Construction preferences',expanded=False):
        use=st.checkbox('Prioritize simple reinforcement grids',value=True,key=P+'build129')
        cols=st.columns(3)
        pmin=cols[0].selectbox('Preferred minimum spacing (mm)',list(range(50,301,25)),index=2,key=P+'min129',disabled=not use)
        nd=cols[1].selectbox('Maximum bar sizes',[1,2,3,4],index=1,key=P+'db129',disabled=not use)
        ns=cols[2].selectbox('Maximum spacing types',[1,2,3,4],index=1,key=P+'sp129',disabled=not use)
        st.caption(build.SCOPE)
    construction=(pmin,nd,ns) if use else None
    zs=st.session_state.get(ZKEY,{})
    zsig=zs.get('signature',())
    zoning=zs.get('study') if len(zsig)>=2 and zsig[:2]==(z.VERSION,result['fingerprint']) else None
    if zoning and not zoning.get('zones'):zoning=None
    payload=upload.getvalue() if upload else None
    sig=(e.VERSION,result['fingerprint'],hashlib.sha256(payload).hexdigest() if payload else None,exposure,declared,target,zsig if zoning else None,tuple((v['start'],v['end'],tuple(v['steel'].spacing)) for v in zoning['zones']) if zoning else (),construction)
    if st.session_state.get(KEY,{}).get('signature')!=sig:st.session_state.pop(KEY,None)
    if st.button('Find integrated design alternatives',key=P+'run',disabled=not (upload and declared),type='primary'):
        st.session_state.pop(KEY,None);bar=st.progress(0.,text='Checking joint design catalogue…')
        try:
            rows,cov=service_rows(current_package(st.session_state),payload,upload.name)
            p=st.session_state.get('section_parameters') or {}
            s=e.search(result,rows,cov,p,target=target,exposure=exposure,progress=lambda v,t:bar.progress(v,text=t),construction=construction)
            zone=None;error=None
            if zoning:
                try:zone=e.check_zoning(result,rows,cov,p,zoning,exposure=exposure,target=target)
                except (ValueError,KeyError,ArithmeticError,TypeError) as exc:error=str(exc)
            st.session_state[KEY]={'signature':sig,'study':s,'zone':zone,'zone_error':error,'service_filename':upload.name}
        except (ValueError,KeyError,ArithmeticError,TypeError) as exc:st.warning('Integrated study unavailable: '+str(exc))
        finally:bar.empty()
    saved=st.session_state.get(KEY)
    if not saved:return
    s=saved['study'];t=e.table(s);good=[r for r in s['ranked'] if r['eligible']]
    st.caption(f'{len(s["trials"])} tested layouts · {len(good)} within known numeric target · all overall results REVIEW or FAIL.')
    if not s['complete_coverage']:st.warning('Missing, excluded or mismatched native ULS / Service records — numerical shortlist withheld.')
    if not good:st.warning('No eligible layout in this bounded study. Review controlling checks or expand the design basis.')
    else:
        r=good[0];st.info(f"Least steel before construction preferences: Trial {r['trial']} · {r['mass_kg_m2']:.2f} kg/m² · ULS {r['uls_dc']:.3f} · Service {r['sls_dc']:.3f} · REVIEW REQUIRED")
    shortlist=options(s)
    if not shortlist.empty:
        st.markdown('**Decision shortlist · uniform layouts**')
        st.caption('AASHTO LRFD 9th Edition · tested numeric limits only. Compare minimum steel, minimum changed mats and greater reserve. Changed mats is a layout-change proxy, not a cost estimate. All options require engineering review.')
        st.dataframe(shortlist,hide_index=True,width='stretch')
    if construction is not None:
        st.markdown('**Construction-aware comparison · tested layouts**')
        ct=build.compare(result,s,saved.get('zone'),construction)
        if ct.empty:st.warning('No complete numerical alternative available for construction comparison.')
        else:
            if not ct['Preferences met'].any():st.warning('No tested layout meets all construction preferences. Review or expand the preference catalogue; code checks are unchanged.')
            chosen=ct[ct['Preferences met']]
            if not chosen.empty:
                v=chosen.iloc[0]
                st.info(f"Least nominal steel within construction preferences: {v['Alternative']} · {v['Steel (kg/m²)']:.2f} kg/m² · ULS {v['ULS D/C']:.3f} · SLS {v['SLS D/C']:.3f} · REVIEW REQUIRED")
            st.dataframe(ct[['Alternative','Decision','Min spacing (mm)','Steel (kg/m²)','ULS D/C','SLS D/C','Preference issue','Status']],hide_index=True,width='stretch')
            with st.expander('Construction layout, quantities and development references'):
                st.dataframe(ct,hide_index=True,width='stretch')
            st.download_button('Download construction comparison CSV',ct.to_csv(index=False).encode('utf-8-sig'),file_name='Deck_Construction_Comparison_REVIEW.csv',mime='text/csv',key=P+'build129_csv')
        st.caption(build.SCOPE+' Total kg requires a complete rectangular mesh. Spacing types count actual combined grid pitches for the zoned alternative. Edge flag refers only to a clipped extension or deck edge, not verified anchorage.')
    with st.expander('All tested alternatives',expanded=shortlist.empty):
        st.dataframe(t,hide_index=True,width='stretch')
    lookup={r['trial']:r for r in s['trials']};i=st.selectbox('Inspect integrated alternative',list(t.Trial),index=list(t.Trial).index(0),key=P+'select_'+hashlib.sha256(str(sig).encode()).hexdigest()[:12]);r=lookup[i]
    st.markdown('**Code-aware next actions · selected trial**')
    st.caption('AASHTO LRFD 9th Edition (2020). Tested alternatives retain fixed source forces; conditional code routes are review actions, not automatic relaxations.')
    actions=diagnose(s,i)
    if not actions.empty:
        st.dataframe(actions[['Check','Finding','D/C','Tested alternative','Alternative D/C']],hide_index=True,width='stretch')
        with st.expander('Code references, source and next actions',expanded=True):
            st.dataframe(actions[['Check','Source','Code basis','Next action','Conditions / limitations']],hide_index=True,width='stretch')
        st.download_button('Download code-aware actions CSV',actions.to_csv(index=False).encode('utf-8-sig'),file_name='Deck_Code_Actions_REVIEW.csv',mime='text/csv',key=P+'actions_csv')
    with st.expander('Before / after · native N–M field maps',expanded=False):
        st.caption('All ULS cases; identical color scale and geometry. Field-only D/C, not overall ULS/SLS acceptance. Smooth colors and isolines are display-only. Exact source peaks remain marked.')
        from concrete_pmm_pro.visualization.slab_visualpro128 import comparison,VIEWS
        from concrete_pmm_pro.visualization.slab_smooth116 import MODES
        available=[v['trial'] for v in s['trials'] if v['trial']!=0 and v.get('uls') and 'comparison_field' in v['uls']]
        if s['complete_coverage'] and available:
            choice=st.selectbox('Compare alternative',available,index=available.index(i) if i in available else 0,key=P+'compare128_trial')
            view128=st.selectbox('Field / reinforcement mat',VIEWS,key=P+'compare128_view')
            mode128=st.radio('Map display',MODES,index=1,horizontal=True,key=P+'compare128_mode')
            if st.checkbox('Show comparison maps',value=False,key=P+'compare128_show'):
                try:
                    figs,layout=comparison(result,s,choice,view128,mode128)
                    for col,fig128,j in zip(st.columns(2),figs,range(2)):
                        with col:st.plotly_chart(fig128,width='stretch',key=P+'compare128_plot'+str(j))
                    st.dataframe(layout,hide_index=True,width='stretch')
                    st.caption('Uniform reinforcement layout only; no bar placement, cutoff, anchorage or final design approval inferred.')
                except (ValueError,KeyError,TypeError) as exc:st.warning('Comparison unavailable: '+str(exc))
        else:st.caption('No current complete trial field evidence; numerical comparison withheld.')
    if r['ld_mm'] is not None:
        from concrete_pmm_pro.analysis.slab_shell56 import GROUPS
        st.dataframe(pd.DataFrame({'Mat':GROUPS,'Required straight ld reference (mm)':r['ld_mm'],'Anchorage status':'REVIEW REQUIRED'}),hide_index=True,width='stretch')
    if r['sls_governor']:st.dataframe(pd.DataFrame([r['sls_governor']]),hide_index=True,width='stretch')
    if saved['zone']:
        q=saved['zone'];st.markdown('**Existing continuous + supplemental zone alternative**');st.warning(q['status']+' · existing ULS zoning rechecked for Service, not reoptimized. No credit in extension strips.')
        st.caption(f"ULS {q['uls_dc']:.3f} · SLS {q['sls_dc']:.3f} · nominal steel {q['detail']['detail_mass']:,.0f} kg (excludes laps and waste)")
        st.dataframe(q['checks'],hide_index=True,width='stretch')
    elif saved['zone_error']:st.warning('Zone comparison unavailable: '+saved['zone_error'])
    else:st.caption('No current zoning study to recheck; uniform layouts only.')
    st.caption(e.SCOPE)
    st.download_button('Download integrated comparison CSV',t.to_csv(index=False).encode('utf-8-sig'),file_name='Deck_Integrated_Alternatives_REVIEW.csv',mime='text/csv',key=P+'csv')
