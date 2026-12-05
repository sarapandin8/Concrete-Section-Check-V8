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


def render(result):
    from . import analysis_page as ap
    st=ap.st
    if not enabled(st.session_state):return
    with st.expander('Code-aware design advisor · temporary stress / auxiliary reinforcement',expanded=True):
        st.caption(aux.CLAUSE)
        st.caption(aux.NOTE)
        try:out=calculate(result)
        except (ValueError,TypeError,KeyError,ArithmeticError,AttributeError) as exc:
            st.warning('Conditional advisor unavailable: '+str(exc));return
        for r in out['summaries']:
            st.markdown(f"**{r['stage']} — {r['status']}**")
            st.caption(f"Current D/C {r['current_dc']:.3f} · conditional stress D/C {r['conditional_dc']:.3f} · peak tension {r['max_tension_mpa']:.3f} MPa vs {r['bonded_mpa']:.3f} MPa")
            if r['conditional_dc']>1:st.write(f"At fixed stresses, minimum stage strength for conditional limits: {r['minimum_fc_fixed_stress_mpa']:.2f} MPa. Recalculate losses and stresses at actual stage age; review lifting position or strand layout.")
            if not r['potential_steel_sufficient']:st.write(f"Review tensile-face bars at x = {r['deficit_x_m']:.3f} m. Additional reference-grade area: {r['max_additional_area_mm2']:.1f} mm²." if r['max_additional_area_mm2'] is not None else 'No reference steel grade available; specify grade before sizing.')
            if r['low_tension_zone_classification_review']:st.caption(f"{r['low_tension_zone_classification_review']} low-tension rows require classification outside the precompressed tensile zone or adequate bonded steel; low stress alone is not approval.")
            if not r['recorded_development_sufficient']:st.write('Verify continuous bonded bars, actual cutoffs, full-yield development length and end anchorage from drawings. No unverified strength credit.')
        st.dataframe(pd.DataFrame(out['summaries']),hide_index=True,width='stretch')
        stage=st.selectbox('Auxiliary steel station detail',STAGES,key='igird_auxrebar113_stage')
        st.dataframe(pd.DataFrame([r for r in out['rows'] if r['stage']==stage]),hide_index=True,width='stretch')
        st.caption('T = integral of positive linear concrete stress over the actual gross section; As = T/fs, fs = min(0.5fy, 30 ksi). Mixed grades checked using sum(As_i fs_i). Full tensile force, not excess above the original limit. No automatic model or profile changes.')
        st.info('Use the strength-first lifting alternatives below. Every alternative requires loss, ULS/SLS and detailing verification before adoption.')
