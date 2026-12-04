"""Report adapters for Analysis-owned Plotly figures; no new curves or solver calls."""
from __future__ import annotations

import hashlib
import json
import pandas as pd


def figure_digest(fig):
    return hashlib.sha256(json.dumps(json.loads(fig.to_json()),sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()


def section_stress(state, spec):
    from concrete_pmm_pro.core.models import SectionGeometry
    from concrete_pmm_pro.serviceability.models import ServiceabilitySummary
    from concrete_pmm_pro.serviceability.cracking import classify_service_stress_results_for_cracking
    from concrete_pmm_pro.visualization import sls_stress as viz
    summary = state.get('serviceability_summary')
    if summary is None:
        return None
    if isinstance(summary, dict):
        summary = ServiceabilitySummary.model_validate(summary)
    case = spec.get('case')
    if not case or not any(row.combo_name == case for row in summary.stress_results):
        return None
    # Same deterministic classification of existing stress points used by Analysis.
    # Do not consume a possibly stale cached classification from another result.
    cracking = classify_service_stress_results_for_cracking(summary, summary.settings)
    data = viz.service_stress_results_to_plot_dataframe(summary, cracking, case)
    if data.empty:
        return None
    if spec['plot'] == 'native_sls_bar':
        return viz.make_sls_stress_bar_figure(data, case)
    geometry = state.get('section_geometry')
    if isinstance(geometry, dict):
        geometry = SectionGeometry.model_validate(geometry)
    if geometry is None:
        return None
    return viz.make_sls_section_stress_figure(geometry, data, case, show_labels=True)


BEAM_ROWS = {'Flexure':'flexure_preview_df','Shear':'shear_check_df',
             'Torsion':'torsion_check_df','Shear + Torsion':'combined_vt_df'}


def beam(state, spec):
    from concrete_pmm_pro.ui import analysis_page as ap
    from .workflow_reports import workflow_key
    key = workflow_key(state)
    if key not in ('building_beam','bridge_beam','railway_u'):
        return None  # I-girder/crossbeam use their own source-qualified routes.
    check = spec.get('plot_check')
    entry = (state.get('_beam_girder_uls_manual_calculation_cache') or {}).get(check)
    if not isinstance(entry, dict) or check not in BEAM_ROWS:
        return None
    def rows(name):
        value = entry.get(name)
        return value.copy(deep=True) if isinstance(value, pd.DataFrame) else None
    result = rows(BEAM_ROWS[check])
    if result is None or result.empty:
        return None
    active = ap._active_beam_uls_demand_dataframe_from_session(state)
    if active.empty:
        return None
    route = ap._beam_uls_strength_route_from_state(state,is_bridge=key!='building_beam',is_building=key=='building_beam')
    if entry.get('input_hash') and entry['input_hash'] != ap._beam_uls_check_input_hash(state,active,strength_route=route,check_name=check):
        return None
    if ap._beam_uls_is_precast_composite_bridge(state,is_bridge=key!='building_beam'):
        return None  # specialized UI adapter is required; never substitute a generic chart
    code = route.display_code_label
    if check == 'Flexure':
        fig = ap._make_beam_uls_flexure_preview_figure(active,result,code_label=code)
    elif check == 'Shear':
        fig = ap._make_beam_uls_shear_capacity_figure(active,result,code_label=code,
            boundary_capacity_df=rows('shear_boundary_capacity_df'),critical_section_df=rows('shear_critical_section_df'))
    elif check == 'Torsion':
        fig = ap._make_beam_uls_torsion_capacity_figure(active,result,code_label=code,
            boundary_capacity_df=rows('torsion_boundary_capacity_df'))
    else:
        if not ap._beam_uls_combined_vt_has_finite_utilization(result):
            return None
        fig = ap._make_beam_uls_combined_vt_utilization_figure(result,code_label=code)
    return ap._prepare_beam_uls_static_figure(fig)


def pmm(state, spec):
    """Use the optional Analysis 3D dashboard builder with its default layers.

    Select the report's governing case explicitly. No capacity is recomputed;
    the visual interpolation is the same as Analysis, not a new design check.
    """
    from concrete_pmm_pro.analysis.result_models import pmm_result_to_display_dataframe
    from concrete_pmm_pro.core.models import LoadCase
    from concrete_pmm_pro.visualization import pmm_dashboard as viz
    result = state.get('rc_pmm_result') or state.get('pmm_result')
    dc = state.get('rc_demand_capacity_result') or state.get('demand_capacity_summary') or state.get('dc_summary')
    if result is None or dc is None:
        return None
    cases = [LoadCase.model_validate(c) if isinstance(c,dict) else c for c in (state.get('load_cases') or [])]
    active = viz.get_active_uls_load_cases(cases)
    selected = [c for c in active if c.name == spec.get('case')]
    if len(selected) != 1:
        return None
    data = pmm_result_to_display_dataframe(result)
    if data.empty:
        return None
    return viz.make_pmm_3d_dashboard_figure(data, viz.demand_load_cases_to_display_dataframe(active),
        selected[0], dc, show_surface=True, show_current_pu_slice=True,
        show_raw_points=False, show_selected_load_point=True, show_all_uls_load_points=False)
