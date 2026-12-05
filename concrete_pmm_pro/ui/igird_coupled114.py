"""Explicit read-only joint study; runtime only, never feeds report or summary."""
import hashlib,json
import pandas as pd
from . import igird_sls53_results as native
from concrete_pmm_pro.serviceability import igird_coupled114 as advisor, igird_auxrebar113 as aux, igird_stageopt112 as opt
from concrete_pmm_pro.serviceability.igird_stage111 import enabled
from concrete_pmm_pro.analysis.igird_modelsync109 import raw,FLEX,VT
KEY='_igird_coupled114_runtime'


def signature(state,result):
    values=[result['signature'],raw(state,FLEX),raw(state,VT),state.get('rebar_materials'),state.get('section_has_ordinary_rebar'),state.get('rebars_valid_for_analysis')]
    return hashlib.sha256(json.dumps(native._plain(values),sort_keys=True,allow_nan=False).encode()).hexdigest()


def calculate(result):
    from . import analysis_page as ap
    s=ap.st.session_state
    if native.current(s) is not result:raise ValueError('Recalculate SLS first.')
    before=signature(s,result)
    out=advisor.study(s,result=result,system=ap._beam_girder_system_settings_for_analysis(),
        breakdowns={x:ap._girder_sls_auto_load_breakdown(x) for x in opt.STAGES},
        profiles={x:ap._girder_stage_limit_profile_for_diagram(x) for x in opt.STAGES},
        strengths={x:ap._girder_fc_for_sls_limit_preview(x) for x in opt.STAGES},
        final_fc=ap._girder_fc_for_sls_limit_preview('Service stage'),loads=ap._beam_sls_load_rows_from_session_state())
    if native.current(s) is not result or before!=signature(s,result):raise ValueError('Inputs changed; recalculate SLS.')
    return {'signature':before,'study':out}


def render(result):
    from . import analysis_page as ap
    st=ap.st;s=st.session_state
    if not enabled(s):return
    with st.expander('Joint design alternatives · temporary stress and final service',expanded=False):
        st.caption(aux.CLAUSE);st.caption(advisor.NOTE)
        saved=s.get(KEY)
        if not isinstance(saved,dict) or saved.get('signature')!=signature(s,result):s.pop(KEY,None);saved=None
        if st.button('Evaluate joint design alternatives',key='igird_coupled114_run'):
            s.pop(KEY,None);saved=None
            try:
                with st.spinner('Checking coupled alternatives at common stations…'):saved=calculate(result)
                s[KEY]=saved
            except (ValueError,KeyError,TypeError,ArithmeticError,AttributeError) as exc:st.error(str(exc))
        if saved is None:return
        out=saved['study'];cs=out['candidates'];best=cs[0];baseline=next(c for c in cs if c['baseline'])
        st.caption(f"{len(cs)} alternatives · {out['stations']} common temporary stations · {best['service']['points']} final service fiber results per alternative")
        st.markdown('**First option to investigate — '+best['status']+'**')
        st.caption('Ranking: fewer screening conflicts first, then lowest mathematical stage strength target; not a cost or constructability optimum. Targets are minimums, not instructions to reduce specified strength.')
        st.write(f"Lift a = {best['a_m']:.3f} m; existing sleeves {best['delta_m']:+.2f} m. Conditional release/lift strength target {best['release_lift_fc_target_mpa']:.2f} MPa (current layout {baseline['release_lift_fc_target_mpa']:.2f} MPa). Final service D/C {best['service']['dc']:.3f}.")
        st.caption(f"At current stage strengths: worst conditional temporary D/C = {max(v['conditional_dc'] for v in best['checks'].values()):.3f}. Conditional targets do not change current limits.")
        st.warning('No design approval. Verify stage strength, auxiliary reinforcement and development, debonding limits, recalculate losses, and rerun ULS/SLS before adopting any option.')
        st.dataframe(pd.DataFrame([{'Lift a (m)':c['a_m'],'Sleeve change (m)':c['delta_m'],'Current layout':c['baseline'],'Release/lift target (MPa)':c['release_lift_fc_target_mpa'],'Construction target (MPa)':c['construction_fc_target_mpa'],'Current strength conditional D/C':max(v['conditional_dc'] for v in c['checks'].values()),'Additional tensile force (kN)':c['max_potential_deficit_kN'],'Final service D/C':c['service']['dc'],'Status':c['status'],'Reasons':'; '.join(c['reasons'])} for c in cs]),hide_index=True,width='stretch')
        k='igird_coupled114_detail'
        if s.get(k,0) not in range(len(cs)):s.pop(k,None)
        i=st.selectbox('Joint alternative detail',range(len(cs)),format_func=lambda i:f"a={cs[i]['a_m']:.3f} m; sleeves {cs[i]['delta_m']:+.2f} m",key=k)
        c=cs[i]
        st.dataframe(pd.DataFrame([{'Stage':stage,**{k:v for k,v in d.items() if k!='control'},'Governing x (m)':d['control']['x']} for stage,d in c['checks'].items()]),hide_index=True,width='stretch')
        st.write('Final service governing point:',c['service']['control'])
        for note in out['excluded']:st.caption('Excluded: '+note)
