"""Rebar edits coexist with native shell import, slab checks and report routes."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from concrete_pmm_pro.analysis import slab_top65 as top
from concrete_pmm_pro.io import slab_shell_import as shell
from concrete_pmm_pro.ui.navigation import loads_subpages_for_session, analysis_subpages_for_session
from test_igird_rebaredit24 import model, run, widget_edit
from test_slab_connections59 import connected_state

ROOT = Path(__file__).resolve().parents[1]


def test_actual_app_preserves_shell_package_through_rebar_edits_and_slab_calculation():
    state = model()
    slab = connected_state()
    state[shell.BANK_KEY] = slab[shell.BANK_KEY]
    state['section_parameters'].update(slab['section_parameters'])
    state['beam_girder_interface_shear_settings'] = slab['beam_girder_interface_shear_settings']
    assert 'Slab Shell Results' in loads_subpages_for_session(state)
    assert 'Slab Reinforcement' in analysis_subpages_for_session(state)
    forces = state[shell.BANK_KEY].tables['forces'].copy(deep=True)
    state.update({'_nav_active_workspace': 'Sections', '_nav_sections_subpage': 'Rebar'})
    at = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=60)
    for key, value in state.items():
        at.session_state[key] = deepcopy(value)
    with patch.object(shell, 'parse_files', side_effect=AssertionError('Navigation reparsed shell files')):
        run(at)
        widget_edit(at, {'0': {'Bar Size': 'DB32'}, '1': {'Bar Size': 'DB25'}})
        bars = at.session_state['rebar_table'].copy(deep=True)
        at.session_state['_nav_active_workspace'] = 'Loads'
        at.session_state['_nav_loads_subpage'] = 'Slab Shell Results'
        run(at)
        assert at.button(key='slab_shell55_open_analysis')
        at.button(key='slab_shell55_open_analysis').click(); run(at)
        assert at.session_state['_nav_analysis_subpage'] == 'Slab Reinforcement'
        calculate = at.button(key='slab_shell55_aashto62_calculate')
        assert not calculate.disabled
        calculate.click(); run(at)
        assert top.RESULT_KEY in at.session_state, [e.value for e in at.error]
        assert not at.session_state[top.RESULT_KEY]['summary'].empty
        for page in ('Result Summary', 'Report / QA', 'Sections'):
            at.session_state['_nav_active_workspace'] = page
            run(at)
        pd.testing.assert_frame_equal(bars, at.session_state['rebar_table'])
        pd.testing.assert_frame_equal(forces, at.session_state[shell.BANK_KEY].tables['forces'])
