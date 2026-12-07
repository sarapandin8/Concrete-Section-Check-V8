"""Mixed perimeter bar sizes, immediate widget commits and display-only symbols."""
from copy import deepcopy
import json
import math
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from concrete_pmm_pro.geometry.rebar_layout import generate_perimeter_rebar_layout
from concrete_pmm_pro.io.project_io import (
    apply_project_to_session_state, project_from_json,
    project_from_session_state, project_to_json,
)
from concrete_pmm_pro.ui import analysis_page as ap, rebar_page as rp
from concrete_pmm_pro.visualization import create_section_preview

ROOT = Path(__file__).resolve().parents[1]


def model():
    state = {}
    apply_project_to_session_state(project_from_json(
        (ROOT / 'qa/fixtures/I_Girder_20m.json').read_text()), state)
    generated = generate_perimeter_rebar_layout(
        state['section_geometry'], bar_size='DB16', diameter_mm=16,
        material='SD40', edge_offset_mm=50, target_spacing_mm=150,
    )
    assert generated.ok
    rp.apply_generated_perimeter_layout_state(state, generated.table)
    return state


def edit(state, rows, *, added=None, deleted=None):
    key = f"rebar_data_editor_{state['rebar_editor_revision']}"
    state[key] = {'edited_rows': rows, 'added_rows': added or [], 'deleted_rows': deleted or []}
    rp.commit_longitudinal_rebar_editor_state(state, key, rp.load_rebar_database())
    assert key not in state


def test_top_bottom_sizes_keep_web_coordinates_and_publish_exact_area():
    state = model()
    original = state['rebar_table'].copy(deep=True)
    top = original.index[original.y_mm == original.y_mm.max()].tolist()
    bottom = original.index[original.y_mm == original.y_mm.min()].tolist()
    edits = {i: {'Bar Size': 'DB25'} for i in top}
    edits.update({i: {'Bar Size': 'DB32'} for i in bottom})
    edit(state, edits)
    table = state['rebar_table']
    pd.testing.assert_frame_equal(table[['Label', 'x_mm', 'y_mm', 'Count']], original[['Label', 'x_mm', 'y_mm', 'Count']])
    assert table.loc[top, 'Diameter_mm'].eq(25).all()
    assert table.loc[bottom, 'Diameter_mm'].eq(32).all()
    assert table.loc[bottom, 'Material'].eq('SD50').all()
    assert table.drop(index=top + bottom)['Bar Size'].eq('DB16').all()
    expected = math.pi / 4 * (len(top) * 25**2 + len(bottom) * 32**2 + (len(table)-len(top)-len(bottom)) * 16**2)
    assert sum(bar.area_mm2 for bar in state['rebars']) == pytest.approx(expected)
    assert state['rebars_valid_for_analysis']
    # A normal rerun must not restore the generator's uniform DB16 size.
    pd.testing.assert_frame_equal(table, rp.normalize_rebar_table_for_bar_size_sync(table, table, rp.load_rebar_database()))


def test_sequential_edits_add_delete_and_custom_override_survive_widget_rotation():
    state = model()
    edit(state, {0: {'Bar Size': 'DB25'}, 1: {'Bar Size': 'DB32'}})
    edit(state, {1: {'Diameter_mm': 30.0}})
    label = state['rebar_table'].iloc[1].Label
    edit(state, {}, deleted=[0])
    assert state['rebar_table'].iloc[0].Label == label
    assert state['rebar_table'].iloc[0].Diameter_mm == 30
    added = {'Active': True, 'Label': 'EXTRA', 'x_mm': 0., 'y_mm': 0., 'Bar Size': 'DB20', 'Count': 1}
    edit(state, {}, added=[added])
    edit(state, {0: {'Bar Size': 'DB28'}})
    assert state['rebar_table'].Label.eq('EXTRA').sum() == 1
    assert state['rebar_table'].iloc[-1].Diameter_mm == 20
    assert state['rebar_table'].iloc[0].Diameter_mm == 28


def test_modified_sizes_survive_json_and_invalidate_existing_strength_hash():
    state = model()
    rows = pd.DataFrame(state['beam_uls_loads_table'])
    route = ap._beam_uls_strength_route_from_state(state, is_bridge=True, is_building=False)
    before = ap._beam_uls_check_input_hash(state, rows, strength_route=route, check_name='Shear + Torsion')
    edit(state, {0: {'Bar Size': 'DB32'}})
    after = ap._beam_uls_check_input_hash(state, rows, strength_route=route, check_name='Shear + Torsion')
    assert before != after
    restored = {}
    apply_project_to_session_state(project_from_json(project_to_json(project_from_session_state(state))), restored)
    pd.testing.assert_frame_equal(state['rebar_table'], restored['rebar_table'], check_dtype=False)
    assert [bar.diameter_mm for bar in restored['rebars']] == [bar.diameter_mm for bar in state['rebars']]


def test_enlarged_symbols_change_no_geometry_steel_area_or_shared_preview():
    state = model()
    edit(state, {0: {'Bar Size': 'DB32'}})
    before = deepcopy(state['rebars'])
    fig = rp.longitudinal_rebar_preview(state['section_geometry'], state['rebars'])
    ordinary = next(t for t in fig.data if t.name == 'Rebar')
    assert ordinary.marker.size[0] == 16
    assert min(ordinary.marker.size) == 8
    assert 'actual diameter shown above' in ordinary.text[0]
    circles = [s for s in fig.layout.shapes if s.type == 'circle']
    assert [s.x1 - s.x0 for s in circles] == pytest.approx([b.diameter_mm for b in before])
    assert state['rebars'] == before
    small = rp.longitudinal_rebar_preview(state['section_geometry'], state['rebars'], symbol_size_px=4)
    assert next(t for t in small.data if t.name == 'Rebar').marker.size[0] == 8
    default = create_section_preview(state['section_geometry'], rebars=state['rebars'])
    assert next(t for t in default.data if t.name == 'Rebar').marker.size == 4


SCRIPT = '''
import streamlit as st
from concrete_pmm_pro.ui.rebar_page import render_rebar_page
page = st.radio('QA page', ['Rebar', 'Other'])
if page == 'Rebar': render_rebar_page()
'''


def run(at):
    at.run(timeout=40)
    assert not at.exception, [e.message for e in at.exception]


def widget_edit(at, rows):
    """Send the table patch together with its form Apply submit event."""
    states = at._tree.get_widget_states()
    editor = next(df for df in at.dataframe if str(df.key).startswith('rebar_data_editor_'))
    event = states.widgets.add()
    event.id = editor.proto.id
    event.string_value = json.dumps({'edited_rows': rows, 'added_rows': [], 'deleted_rows': []})
    submit = next(b for b in at.button if b.label == "Apply table changes"
                  and "FormSubmitter:csp_apply_table152_rebar_data_editor_" in b.proto.id)
    trigger = states.widgets.add()
    trigger.id = submit.proto.id
    trigger.trigger_value = True
    at._run(states, timeout=40)
    assert not at.exception, [e.message for e in at.exception]


def test_live_auto_apply_first_edit_navigation_and_display_slider():
    at = AppTest.from_string(SCRIPT)
    state = model()
    state['rebar_input_mode'] = 'Auto perimeter layout'
    for key, value in state.items():
        at.session_state[key] = deepcopy(value)
    run(at)
    at.button(key='rebar_apply_perimeter_layout').click()
    run(at)
    original = at.session_state['rebar_table'].copy(deep=True)
    widget_edit(at, {'0': {'Bar Size': 'DB32'}})
    assert at.session_state['rebar_table'].iloc[0].Diameter_mm == 32
    assert at.session_state['rebars'][0].diameter_mm == 32
    widget_edit(at, {'1': {'Bar Size': 'DB25'}})
    assert at.session_state['rebar_table'].iloc[0]['Bar Size'] == 'DB32'
    assert at.session_state['rebar_table'].iloc[1].Diameter_mm == 25
    snapshot = at.session_state['rebar_table'].copy(deep=True)
    at.slider(key='longitudinal_rebar_symbol_size_px').set_value(12)
    run(at)
    pd.testing.assert_frame_equal(snapshot, at.session_state['rebar_table'])
    at.radio[0].set_value('Other'); run(at)
    at.radio[0].set_value('Rebar'); run(at)
    pd.testing.assert_frame_equal(snapshot, at.session_state['rebar_table'])
    pd.testing.assert_frame_equal(original[['Label', 'x_mm', 'y_mm']], snapshot[['Label', 'x_mm', 'y_mm']])


def test_actual_app_edit_summary_report_and_project_inputs(monkeypatch):
    at = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=40)
    state = model()
    state.update({'_nav_active_workspace': 'Sections', '_nav_sections_subpage': 'Rebar'})
    for key, value in state.items():
        at.session_state[key] = deepcopy(value)
    loads = deepcopy(state['beam_uls_loads_table'])
    def forbidden(*args, **kwargs):
        raise AssertionError('Rebar, Summary and Report must not run strength solvers')
    for name in ('_beam_uls_calculate_selected_check', '_beam_uls_flexure_preview_dataframe',
                 '_beam_uls_igird_torsion_diagram_capacity_dataframe', '_beam_uls_igird_shear_diagram_capacity_dataframe'):
        monkeypatch.setattr(ap, name, forbidden)
    run(at)
    widget_edit(at, {'0': {'Bar Size': 'DB32'}, '1': {'Bar Size': 'DB25'}})
    snapshot = at.session_state['rebar_table'].copy(deep=True)
    for page in ('Result Summary', 'Report / QA', 'Sections'):
        at.session_state['_nav_active_workspace'] = page
        run(at)
        pd.testing.assert_frame_equal(snapshot, at.session_state['rebar_table'])
    pd.testing.assert_frame_equal(pd.DataFrame(loads), pd.DataFrame(at.session_state['beam_uls_loads_table']))

