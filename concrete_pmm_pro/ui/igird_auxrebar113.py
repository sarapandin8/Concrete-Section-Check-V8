"""Analysis-only, read-only conditional code advisor using current native results."""
import pandas as pd
from concrete_pmm_pro.serviceability import igird_auxrebar113 as aux
from concrete_pmm_pro.serviceability.igird_stage111 import enabled
from concrete_pmm_pro.serviceability.igird_stageopt112 import STAGES
from . import igird_sls53_results as native


def calculate(result):
    from . import analysis_page as ap
    s=ap.st.session_state
    if native.current(s) is not result: raise ValueError('Recalculate SLS before reviewing code options.')
    return aux.audit(s,result,{stage:ap._girder_fc_for_sls_limit_preview(stage) for stage in STAGES})


def render(result, *, stage):
    from . import analysis_page as ap
    from .igird_lifting_review136 import auxiliary_actions
    st=ap.st
    if not enabled(st.session_state) or stage not in STAGES:return
    st.markdown("##### What to review — "+stage.replace(" stage",""))
    try:
        out=calculate(result)
        r=next(item for item in out['summaries'] if item['stage']==stage)
    except (ValueError,TypeError,KeyError,ArithmeticError,AttributeError,StopIteration) as exc:
        st.warning('Conditional advisor unavailable: '+str(exc));return
    st.caption(f"Conditional bonded-steel screen · D/C {r['conditional_dc']:.3f} · "
               f"Peak tension {r['max_tension_mpa']:.3f} / {r['bonded_mpa']:.3f} MPa")
    actions=auxiliary_actions(r, final_fc=ap._girder_fc_for_sls_limit_preview("Service stage"))
    if actions:
        st.markdown('\n'.join(f'{i}. {action}' for i, action in enumerate(actions, 1)))
    else:
        st.info('No additional issue identified by this conditional screen; engineering review remains required.')
    st.caption("Conditional values are not the current allowable limits or an approval. "
               "Keep the current profile until eligibility and detailing are verified.")
    with st.expander('Auxiliary reinforcement / Code basis and station audit',expanded=False):
        st.caption(aux.CLAUSE)
        st.caption(aux.NOTE)
        st.dataframe(pd.DataFrame(out['summaries']),hide_index=True,width='stretch')
        audit_stage=st.selectbox('Auxiliary steel station detail',STAGES,index=STAGES.index(stage),
                                 key='igird_auxrebar136_audit_'+stage.replace(' ','_'))
        st.dataframe(pd.DataFrame([row for row in out['rows'] if row['stage']==audit_stage]),hide_index=True,width='stretch')
        st.caption('T = integral of positive linear concrete stress over the actual gross section; As = T/fs, fs = min(0.5fy, 30 ksi). Mixed grades checked using sum(As_i fs_i). Full tensile force, not excess above the original limit. No automatic model or profile changes.')
