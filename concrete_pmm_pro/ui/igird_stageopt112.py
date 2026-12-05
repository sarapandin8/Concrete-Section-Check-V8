"""Explicit Analysis-only advisor. No solver calls from Summary/Report."""
import pandas as pd
from . import igird_sls53_results as results
from concrete_pmm_pro.serviceability import igird_stageopt112 as advisor
from concrete_pmm_pro.serviceability.igird_stage111 import enabled
KEY='_igird_stageopt112_runtime'


def calculate(result):
    from . import analysis_page as ap
    state=ap.st.session_state
    if results.current(state) is not result: raise ValueError('Recalculate SLS before running the advisor.')
    loads=ap._beam_sls_load_rows_from_session_state()
    advisor.validate_scope(state,loads)
    sys=ap._beam_girder_system_settings_for_analysis()
    profiles={s:ap._girder_stage_limit_profile_for_diagram(s) for s in advisor.STAGES}
    strengths={s:ap._girder_fc_for_sls_limit_preview(s) for s in advisor.STAGES}
    breakdowns={s:ap._girder_sls_auto_load_breakdown(s) for s in advisor.STAGES}
    stations={float(x) for s in advisor.STAGES for c in result['stages'][s]['cases'].values() for x in c['raw']['Station x (m)']}
    # Ensure the advisor uses the same assumptions as the current stage result.
    if results.current(state) is not result: raise ValueError('Inputs changed; recalculate SLS before running the advisor.')
    out=advisor.study(state,span=result['span_m'],system=sys,breakdowns=breakdowns,profiles=profiles,strengths=strengths,final_fc=ap._girder_fc_for_sls_limit_preview('Service stage'),loads=loads,native_stations=stations)
    for s,c in out['candidates'][0]['checks'].items():
        if c['dc']+1e-7 < results.ratio(result['stages'][s]['summary'].get('Utilization')):
            raise ValueError('Advisor baseline does not cover the native governing result; review stage assumptions.')
    return {'signature':result['signature'],'study':out}


def render(result):
    from . import analysis_page as ap
    st=ap.st; state=st.session_state
    if not enabled(state): return
    with st.expander('Temporary stage design advisor · sensitivity screening',expanded=False):
        st.caption(advisor.NOTE)
        st.caption('Compare one variable at a time. Review top reinforcement, actual release strength and lifting details separately. No candidate is a design approval.')
        saved=state.get(KEY)
        if not isinstance(saved,dict) or saved.get('signature')!=result['signature']: saved=None;state.pop(KEY,None)
        if st.button('Run temporary-stage sensitivity',key='igird_stageopt112_run'):
            state.pop(KEY,None);saved=None
            try:
                with st.spinner('Evaluating temporary-stage alternatives…'): saved=calculate(result)
                state[KEY]=saved
            except (ValueError,TypeError,KeyError,AttributeError,ArithmeticError) as exc: st.error(str(exc))
        if saved is None:return
        out=saved['study'];base=out['candidates'][0];rows=[]
        for c in out['candidates']:
            rows.append({'Scenario':c['label'],'Type':c['kind'],'Lift a (m)':c.get('a_m'),
                         'Transfer D/C':c['checks'][advisor.STAGES[0]]['dc'],'Lifting D/C':c['checks'][advisor.STAGES[1]]['dc'],
                         'Construction D/C':c['checks'][advisor.STAGES[2]]['dc'],'Worst D/C':c['worst_dc'],
                         'Status':'Preview FAIL' if c['worst_dc']>1 else 'REVIEW'})
        st.caption(f"Shared grid: {out['stations']} stations · nominal spacing ≤ {out['max_grid_step_m']:.3f} m. Baseline may exceed the coarser native graph result.")
        lift=min((c for c in out['candidates'] if c['kind'] in ('lifting','baseline')),key=lambda c:c['checks'][advisor.STAGES[1]]['dc'])
        st.markdown(f"**Lowest sampled lifting D/C:** {lift['checks'][advisor.STAGES[1]]['dc']:.3f} at a = {lift['a_m']:.3f} m (current {base['checks'][advisor.STAGES[1]]['dc']:.3f}).")
        if base['checks'][advisor.STAGES[0]]['dc']>1: st.warning('Changing lifting location cannot resolve transfer-stage exceedance.')
        if all(c['worst_dc']>1 for c in out['candidates']):
            st.warning('None of the sampled one-variable alternatives meets every temporary-stage stress limit. Review tensile-face auxiliary reinforcement and its actual anchorage, release strength evidence and strand layout; do not change the selected limit without verification.')
        st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
        if state.get('igird_stageopt112_detail',0) not in range(len(out['candidates'])): state.pop('igird_stageopt112_detail',None)
        choice=st.selectbox('Scenario calculation details',range(len(out['candidates'])),format_func=lambda i:out['candidates'][i]['label'],key='igird_stageopt112_detail')
        detail=out['candidates'][choice]['checks']
        st.dataframe(pd.DataFrame([{'Stage':s,**r} for s,r in detail.items()]),hide_index=True,width='stretch')
        for note in out['excluded']:st.caption('Excluded sleeve scenario: '+note)
        st.info('Do not adopt candidates without checking lifting hardware/stability, development and losses, auxiliary reinforcement, ULS and final service. Strength scenarios change allowable limits only.')
