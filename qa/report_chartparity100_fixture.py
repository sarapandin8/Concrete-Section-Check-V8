"""Hypothetical Portal Frame CIP fixture; existing production kernels, no UI mocks."""
from concrete_pmm_pro.core.analysis import AnalysisModeSettings
from concrete_pmm_pro.analysis import crossbeam_uls as f, crossbeam_uls_shear as s, crossbeam_uls_torsion as t, crossbeam_uls_combined_vt as v, crossbeam_sls_transfer as sls, crossbeam_sls_deflection as d
from concrete_pmm_pro.state.dirty_state import mark_analysis_current
from tests.test_crossbeam_analysis4c6b_station_geometry import _cip_ready_state
from tests.test_crossbeam_sls1a_transfer_stress import _transfer_row, _service_row
from tests.test_crossbeam_analysis4c7d27_stage_isolated_deflection_workspace import _state as displacement_fixture


def calculated_cip():
    state = _cip_ready_state()
    state['analysis_mode_settings'] = AnalysisModeSettings(member_type='portal_frame_crossbeam')
    length = float(state['crossbeam_ui1_length_m'])
    stations = sorted({0., length, *(float(x.get('x_end_m', x.get('s_end (m)', length))) for x in state['crossbeam_ui1_segment_layout_rows'])})
    state['crossbeam_sls_loads_table'] = [_transfer_row(x, p=5000., m3=200.) for x in stations] + [_service_row(x, p=4000., m3=300.) for x in stations]
    for key, hash_key, prepare, run in (
        (f.CROSSBEAM_ULS_RESULT_KEY, f.CROSSBEAM_ULS_RESULT_HASH_KEY, f.build_crossbeam_uls_flexure_preparation, f.run_crossbeam_uls_flexure),
        (s.CROSSBEAM_ULS_SHEAR_RESULT_KEY, s.CROSSBEAM_ULS_SHEAR_RESULT_HASH_KEY, s.build_crossbeam_uls_shear_preparation, s.run_crossbeam_uls_shear),
        (t.CROSSBEAM_ULS_TORSION_RESULT_KEY, t.CROSSBEAM_ULS_TORSION_RESULT_HASH_KEY, t.build_crossbeam_uls_torsion_preparation, t.run_crossbeam_uls_torsion),
        (v.CROSSBEAM_ULS_COMBINED_VT_RESULT_KEY, v.CROSSBEAM_ULS_COMBINED_VT_RESULT_HASH_KEY, v.build_crossbeam_uls_combined_vt_preparation, v.run_crossbeam_uls_combined_vt),
        (sls.CROSSBEAM_TRANSFER_RESULT_KEY, sls.CROSSBEAM_TRANSFER_RESULT_HASH_KEY, sls.build_crossbeam_transfer_stress_preparation, sls.run_crossbeam_transfer_stress),
        (sls.CROSSBEAM_SERVICE_RESULT_KEY, sls.CROSSBEAM_SERVICE_RESULT_HASH_KEY, sls.build_crossbeam_service_stress_preparation, sls.run_crossbeam_service_stress),
    ):
        prep = prepare(state)
        assert prep.ready, prep.errors
        state[key] = run(prep); state[hash_key] = prep.fingerprint
    # Imported displacements are illustrative FEA inputs, not a solved global frame.
    data = displacement_fixture()
    for key in (d.CROSSBEAM_SLS_DISPLACEMENT_TABLE_KEY, 'crossbeam_sls_deflection_limit_basis', 'crossbeam_sls_deflection_overhang_limit_basis'):
        state[key] = data[key]
    for stage, key, hash_key in ((d.TRANSFER_STAGE, d.CROSSBEAM_SLS_DEFLECTION_TRANSFER_RESULT_KEY, d.CROSSBEAM_SLS_DEFLECTION_TRANSFER_RESULT_HASH_KEY), (d.FINAL_SERVICE_STAGE, d.CROSSBEAM_SLS_DEFLECTION_FINAL_RESULT_KEY, d.CROSSBEAM_SLS_DEFLECTION_FINAL_RESULT_HASH_KEY)):
        prep = d.build_crossbeam_deflection_stage_preparation(state, stage)
        assert prep.ready, prep.errors
        state[key] = d.run_crossbeam_deflection_camber(prep); state[hash_key] = prep.fingerprint
    state.update(project_name='QA Portal Frame CIP (hypothetical)', report_note='QA only: hypothetical inputs and imported displacements. No project design approval.')
    mark_analysis_current(state, workspace='QA production kernels')
    return state
