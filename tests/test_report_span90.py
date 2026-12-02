"""Longitudinal axes use model geometry while data and source gaps remain exact."""
import pandas as pd
import plotly.graph_objects as go
import pytest

from concrete_pmm_pro.reporting.bg40_print import prepare_print_figure
from concrete_pmm_pro.reporting.span_figures import prepare_span_figure
from concrete_pmm_pro.reporting.workflow_figures import beam
from concrete_pmm_pro.visualization.span_coverage import coverage_note, show_span, uls_series


def test_missing_end_stations_are_shaded_without_adding_values():
    figure = go.Figure([
        go.Scatter(name='Demand Mux — U1', x=[5, 10, 18], y=[100, 200, 150], connectgaps=False),
        go.Scatter(name='φMn', x=[5, 10, 18], y=[300, None, 350], connectgaps=False),
        go.Scatter(name='Reference line', x=[0, 20], y=[0, 0]),
    ])
    traces = [trace.to_plotly_json() for trace in figure.data]
    show_span(figure, 20, select=uls_series)
    show_span(figure, 20, select=uls_series)
    assert figure.layout.xaxis.range == (0, 20)
    assert [trace.to_plotly_json() for trace in figure.data] == traces
    assert {(s.x0, s.x1) for s in figure.layout.shapes} == {(0, 5), (18, 20)}
    demand, resistance = figure.layout.meta['span_coverage']['series']
    assert demand['first_m'] == resistance['first_m'] == 5
    assert demand['last_m'] == resistance['last_m'] == 18
    assert resistance['missing_station_count'] == 1
    print_caption = prepare_print_figure(figure, {'kind': 'uls'}, compact=True).caption
    assert 'Model span 0–20 m' in print_caption
    assert 'Resistance: x=5–18 m, 1 unavailable station(s)' in print_caption


def test_full_span_and_source_coordinate_mismatch_are_distinguished():
    figure = go.Figure(go.Scatter(x=[0, 5, 20], y=[0, 150, 0], name='Demand'))
    show_span(figure, 20)
    assert not coverage_note(figure) and not figure.layout.shapes
    figure.add_trace(go.Scatter(x=[-1, 21], y=[5, 6], name='Other case'))
    show_span(figure, 20)
    assert figure.layout.xaxis.range == (-1, 21)
    assert '2 station(s) outside model span' in coverage_note(figure)
    assert figure.layout.meta['span_coverage']['model_span_m'] == [0, 20]


def test_split_crossbeam_regions_do_not_create_a_join_across_supports():
    figure = go.Figure([
        go.Scatter(name='Demand Tu — A', x=[0, 3], y=[2, 3]),
        go.Scatter(name='Demand Tu — A', x=[17, 20], y=[-3, -2]),
        go.Scatter(name='Demand Tu — B', x=[5, 12], y=[2, -2]),
    ])
    traces = [trace.to_plotly_json() for trace in figure.data]
    result = prepare_span_figure(figure, {'crossbeam_ui1_length_m': 20}, {'kind': 'workflow82', 'plot': 'crossbeam'})
    assert result.layout.xaxis.range == (0, 20)
    assert [trace.to_plotly_json() for trace in result.data] == traces
    first, second = result.layout.meta['span_coverage']['series']
    assert first['left_end_available'] and first['right_end_available']
    assert not second['left_end_available'] and not second['right_end_available']


def test_shared_workflow_vt_uses_real_sorted_stations_per_case():
    data = pd.DataFrame({'Case': ['U1', 'U2', 'U1', 'U2'], 'Governing x': ['18.000 m', '20.000 m', '5.000 m', '0.000 m'],
                         'Stress D/C value': [.78, .42, .17, .31]})
    spec = {'kind': 'workflow82', 'plot': 'beam', 'plot_check': 'Shear + Torsion', 'title': 'V–T'}
    state = {'beam_girder_system_settings': {'span_length_m': 20}}
    fig = prepare_span_figure(beam(data, spec), state, spec)
    assert fig.layout.xaxis.range == (0, 20)
    assert list(fig.data[0].x) == [5, 18] and list(fig.data[0].y) == [.17, .78]
    assert list(fig.data[1].x) == [0, 20] and list(fig.data[1].y) == [.31, .42]


def test_slab_profiles_use_their_own_imported_length():
    figure = go.Figure([
        go.Scatter(name='Known max D/C', x=[.25, 1.75], y=[.6, .7], connectgaps=False),
        go.Scatter(name='Limit = 1.0', x=[0, 2], y=[1, 1]),
    ]).update_xaxes(range=[0, 2])
    result = prepare_span_figure(figure, {'beam_girder_system_settings': {'span_length_m': 20}}, {'kind': 'slab_profile'})
    assert result.layout.xaxis.range == (0, 2)
    assert result.layout.meta['span_coverage']['model_span_m'] == [0, 2]
    assert len(result.layout.meta['span_coverage']['series']) == 1


@pytest.mark.parametrize('kind, plot', [('governing_section', None), ('stress_section', None),
                                         ('slab_plan', None), ('workflow82', 'pmm')])
def test_non_station_graphs_keep_their_physical_axes(kind, plot):
    figure = go.Figure(go.Scatter(x=[-5, 5], y=[-5, 5])).update_xaxes(range=[-6, 6])
    result = prepare_span_figure(figure, {'beam_girder_system_settings': {'span_length_m': 20}}, {'kind': kind, 'plot': plot})
    assert result.layout.xaxis.range == (-6, 6)
    assert 'span_coverage' not in (result.layout.meta or {})
