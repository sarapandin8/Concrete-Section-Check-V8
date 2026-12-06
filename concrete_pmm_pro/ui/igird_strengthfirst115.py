"""Analysis-only strength-first advisor."""
import pandas as pd
from . import igird_sls53_results as native, igird_coupled114 as old
from .igird_lifting_review136 import first_screen_option, lowest_strength_in_range, lifting_trial_cards
from concrete_pmm_pro.serviceability import igird_strengthfirst115 as advisor, igird_stageopt112 as opt
from concrete_pmm_pro.serviceability.igird_stage111 import enabled
KEY='_igird_strengthfirst115_runtime'

def calculate(result,minimum_a_m,target_dc=.95):
    from . import analysis_page as ap
    s=ap.st.session_state
    if native.current(s) is not result:raise ValueError('Recalculate SLS first.')
    before=old.signature(s,result)
    out=advisor.study(s,result=result,system=ap._beam_girder_system_settings_for_analysis(),
        breakdowns={x:ap._girder_sls_auto_load_breakdown(x) for x in opt.STAGES},
        profiles={x:ap._girder_stage_limit_profile_for_diagram(x) for x in opt.STAGES},
        strengths={x:ap._girder_fc_for_sls_limit_preview(x) for x in opt.STAGES},
        final_fc=ap._girder_fc_for_sls_limit_preview('Service stage'),loads=ap._beam_sls_load_rows_from_session_state(),minimum_a_m=minimum_a_m,target_dc=target_dc)
    from . import prestress_page as ps
    from concrete_pmm_pro.validation.igird_debonding import igird_debonding_audit,debonding_status
    geom=s.get('section_geometry');table=s['girder_strand_layout_table']
    points=ps._girder_strand_point_layout_dataframe(table,geom)
    if not points.empty:points['Diameter mm']=points['Strand Size'].map(lambda z:ps._strand_size_properties(z)['diameter_mm'])
    audit=igird_debonding_audit(table,span_length_m=result['span_m'],section_parameters=s.get('section_parameters',{}),points=points)
    out['debonding_status']=debonding_status(audit);out['debonding_audit']=audit.to_dict('records')
    if native.current(s) is not result or before!=old.signature(s,result):raise ValueError('Inputs changed; recalculate SLS.')
    return {'signature':before,'minimum_a_m':minimum_a_m,'target_dc':target_dc,'study':out}

def render(result):
    from . import analysis_page as ap
    st=ap.st;s=st.session_state
    if not enabled(s):return
    st.markdown('##### Evaluate lifting alternatives')
    st.caption('Compare lifting position and concrete strength without changing your model. Conditional stress screening only.')
    from concrete_pmm_pro.serviceability.girder_sls_load_components import project_lifting_max_m, IGIRD_PROJECT_LIFTING_NOTE
    span=float(result['span_m']); sys=ap._beam_girder_system_settings_for_analysis()
    a=float(sys.lifting_point_ratio)*span
    project=sys.lifting_distance_m is not None
    upper=project_lifting_max_m(span) if project else a
    lower=min(.001,upper) if project else .01*span
    st.caption(f'Current lifting a = {a:.3f} m from each end · specified final concrete strength is the screening cap.')
    with st.expander('Alternative search settings',expanded=False):
        c1,c2=st.columns(2)
        key='igird_strengthfirst115_project_minimum' if project else 'igird_strengthfirst115_minimum'
        if key in s and not lower <= s[key] <= upper:s.pop(key,None)
        lo=c1.number_input('Minimum trial distance from end (m)',min_value=lower,max_value=upper,value=max(lower,min(.25 if project else .5,upper)),step=.05,format='%.3f',key=key)
        target=c2.number_input('Target D/C (not a code limit)',min_value=.50,max_value=1.,value=.95,step=.01,key='igird_strengthfirst115_target')
        st.caption(IGIRD_PROJECT_LIFTING_NOTE if project else f'Production minimum a = {0.05*span:.3f} m (0.05L). Smaller trials are research only.')
    saved=s.get(KEY)
    if not isinstance(saved,dict) or saved.get('signature')!=old.signature(s,result) or saved.get('minimum_a_m')!=lo or saved.get('target_dc')!=target:s.pop(KEY,None);saved=None
    if st.button('Evaluate lifting alternatives',key='igird_strengthfirst115_run',type='secondary'):
        s.pop(KEY,None);saved=None
        try:
            with st.spinner('Checking strength and lifting alternatives…'):saved=calculate(result,lo,target)
            s[KEY]=saved
        except (ValueError,TypeError,KeyError,ArithmeticError,AttributeError) as exc:st.error(str(exc))
    if saved is None:return
    out=saved['study'];cs=out['candidates'];best=first_screen_option(cs)
    no_in_range = best is None or best['near_end']
    if no_in_range:
        st.warning(f'No in-range trial meets all conditional screens at target D/C {target:.2f}. ' +
                   (f'Project maximum a = {upper:.3f} m.' if project else f'Production minimum a = {0.05*span:.3f} m.'))
    if best:
        title = 'Project-range trial — CONDITIONAL REVIEW' if project else ('Near-end research only — NEAR-END REVIEW' if best['near_end'] else 'First option to investigate — CONDITIONAL REVIEW')
        st.markdown(f'**{title}**')
        ap._render_analysis_summary_strip(lifting_trial_cards(best, a, target, out['final_fc_mpa']), columns=3)
        if best['near_end']:
            st.caption('This trial is outside the production lifting-position range.')
        st.caption(f"Other minimum stage strengths: transfer {best['rounded_targets'][opt.STAGES[0]]:g} MPa "
                   f"· construction {best['rounded_targets'][opt.STAGES[2]]:g} MPa.")
    if no_in_range:
        closest = lowest_strength_in_range(cs)
        if closest:
            st.markdown('**In-range trial requiring the lowest lifting strength — SCREEN EXCEEDS**')
            ap._render_analysis_summary_strip(
                lifting_trial_cards(closest, a, target, out['final_fc_mpa'], at_cap=True), columns=3)
            st.caption(f"Target D/C {target:.2f} · " + ' · '.join(closest['reasons']))
    st.caption(f"{out['stations']} common stations · final strength cap {out['final_fc_mpa']:.2f} MPa · unchanged final service D/C {out['service']['dc']:.3f}. Targets are minimums, not approved strength inputs.")
    if out['debonding_status'] in ('FAIL','ERROR'):st.error('Existing strand detailing: '+out['debonding_status']+' — all alternatives remain stress-only; correct or obtain engineering approval of detailing before adoption.')
    elif out['debonding_status']=='REVIEW':st.warning('Existing strand detailing requires review.')
    rows=pd.DataFrame([{'a (m)':c['a_m'],'Current':c['baseline'],'Transfer target (MPa)':c['targets'][opt.STAGES[0]],'Lifting target (MPa)':c['targets'][opt.STAGES[1]],'Construction target (MPa)':c['targets'][opt.STAGES[2]],'Lifting tension (MPa)':c['checks'][opt.STAGES[1]]['control']['tension_mpa'],'Target lift strength (MPa)':c['rounded_targets'][opt.STAGES[1]],'Lifting D/C at target':c['lifting_dc_at_target'],'Lifting D/C at final fc':c['lifting_dc_at_cap'],'Status':c['status'],'Reasons':'; '.join(c['reasons'])} for c in cs])
    st.warning('Keep sleeves unchanged. Verify actual stage strengths, bonded steel, lifting hardware and stability; recalculate losses and rerun ULS/SLS before adopting any alternative. No scenario is applied.')
    with st.expander('All evaluated positions / Calculation basis',expanded=False):
        st.caption(out['note'])
        st.dataframe(rows,hide_index=True,width='stretch')
        st.markdown('**Current AASHTO debonding audit**')
        st.dataframe(pd.DataFrame(out['debonding_audit']),hide_index=True,width='stretch')
