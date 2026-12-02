"""Report-only compaction keeps calculation records and physical map geometry."""
import pandas as pd
import plotly.graph_objects as go
import pytest
from docx import Document

from concrete_pmm_pro.reporting.bg40_data import Calculation, EvidenceTable
from concrete_pmm_pro.reporting.bg40_print import prepare_print_figure
from concrete_pmm_pro.reporting.bg40_word import _equation
from concrete_pmm_pro.reporting.compact_calculations import (
    calculation_plan, combined_stress_components, shared_development_tables, split_formula,
)
from concrete_pmm_pro.reporting.compact_report import concise_bar_ids


@pytest.mark.parametrize('formula, shared', [
    ('M = P × e = −120.0 kN·m', 'M = P × e '),
    ('D/C ≈ |Vu|/φVn = 0.832', 'D/C ≈ |Vu|/φVn '),
    ('Vu ≤ φVn; status = FAIL', 'Vu ≤ φVn; status = FAIL'),
    ('Vn = Vc + Vs where β = 2.3', 'Vn = Vc + Vs where β = 2.3'),
    ('T = 2Aq; A = 8000', 'T = 2Aq; A = 8000'),
])
def test_formula_split_preserves_every_character(formula, shared):
    method, continuation = split_formula(formula)
    assert method == shared
    assert method + continuation == formula


def test_case_records_share_only_identical_symbolic_method_and_code():
    source = [
        Calculation('ULS A, x=2 m | Shear', 'Vn = Vc + Vs = 127.10', '87.10 + 40', 'FAIL', '5.7.3'),
        Calculation('ULS B, x=8 m | Shear', 'Vn = Vc + Vs = 170.11', '130.11 + 40', 'PASS', '5.7.3'),
        Calculation('ULS B, x=9 m | Shear', 'Vn = Vc + Vs = 160', '120 + 40', 'REVIEW', '22.5'),
        Calculation('ULS C, x=8 m | Shear', 'Vn = 0.75 × (Vc + Vs) = 100', '0.75 × 133.33', 'PASS', '5.7.3'),
    ]
    methods, traces = calculation_plan(source, 7)
    assert [method.id for method in methods] == ['F7.1', 'F7.2', 'F7.3']
    assert [trace.method.id for trace in traces] == ['F7.1', 'F7.1', 'F7.2', 'F7.3']
    for calc, trace in zip(source, traces, strict=True):
        assert (trace.title, trace.substitution, trace.result, trace.method.reference) == (
            calc.title, calc.substitution, calc.result, calc.reference
        )
        assert trace.method.formula + trace.continuation == calc.formula


@pytest.mark.parametrize('values, expected', [
    (['B1', 'B2', 'B4', 'B5'], 'B1–B2, B4–B5'),
    (['B2', 'B1', 'B1', 'B2'], 'B2, B1, B1–B2'),
    (['B01', 'B02'], 'B01, B02'),
    (['A1', 'B2', 'B3'], 'A1, B2–B3'),
])
def test_bar_ranges_preserve_order_gaps_and_literal_ids(values, expected):
    assert concise_bar_ids(values) == expected


def test_stress_panels_retain_all_cases_stations_and_component_values():
    tables = [
        EvidenceTable(f'Service stress components at x={i} m', pd.DataFrame({
            'Parameter': ['Case Name', 'Station x (m)', 'Dead MPa', 'Live MPa'],
            'Value': ['SLS A' if i < 9 else 'SLS B', i, -i/7, i/3],
        }), 'stored SLS')
        for i in range(18)
    ]
    replacements, consumed = combined_stress_components(tables)
    data = replacements[0]
    assert len(data) == 18 and consumed == set(range(1, 18))
    assert data.attrs['report_keep_all']
    assert data.attrs['report_repeat_columns'] == ['Stage', 'Case Name', 'Station x (m)']
    for row, table in zip(data.to_dict('records'), tables, strict=True):
        assert row == {'Stage': 'Service', **dict(table.data.itertuples(index=False, name=None))}


def test_development_tables_merge_only_when_source_and_content_match():
    original = pd.DataFrame({'Bar': ['B1'], 'Stress': [500.0]})
    different_attrs = original.copy()
    different_attrs.attrs['group'] = 'different'
    tables = [
        EvidenceTable(f'{case} strand development trace', values, source)
        for case, values, source in [
            ('A', original, 'source'), ('B', original.copy(), 'source'),
            ('C', original.assign(Stress=500.001), 'source'),
            ('D', different_attrs, 'source'), ('E', original.copy(), 'other'),
        ]
    ]
    assert shared_development_tables(tables, {key: 'C6.'+str(i) for i, key in enumerate('ABCDE', 1)}) == (
        {0: 'Strand development trace | C6.1, C6.2'}, {1}
    )


def test_prose_scope_keeps_ampersand_in_word_text():
    doc = Document()
    original = 'Physical zone; FLEXURE & SHEAR require review.'
    _equation(doc, original, compact=True, prefix='C10.1:')
    assert doc.paragraphs[0].text == 'C10.1: ' + original
    assert not doc._element.xpath('.//m:oMath')


def test_equal_scale_slab_map_fills_plot_width_and_keeps_dc_scale():
    figure = go.Figure(go.Scatter(
        x=[0, 20], y=[-5.5, 5.5], name='D/C', mode='markers',
        marker={'color': [0.12, 2.375], 'cmin': 0, 'cmax': 2.375, 'showscale': True},
    ))
    figure.update_layout(
        xaxis={'range': [0, 20]}, yaxis={'range': [-5.5, 5.5], 'scaleanchor': 'x', 'scaleratio': 1},
        meta={'scope': 'all ULS'}, shapes=[{'type': 'line', 'x0': 0, 'x1': 20, 'y0': 1, 'y1': 1}],
    )
    for number, y in enumerate([3.7, 2.5, 1.3, -1.3, -2.5, -3.7], 1):
        figure.add_annotation(name=f'slab-girder-G{number}', text=f'G{number} · Y={y:+.2f} m', x=20, y=y)
    original = figure.to_json()
    result = prepare_print_figure(figure, {'kind': 'slab_plan'}, compact=True).figure
    layout = result.layout
    plot_width = layout.width - layout.margin.l - layout.margin.r
    plot_height = layout.height - layout.margin.t - layout.margin.b
    assert plot_width / layout.width > .8
    assert plot_height / plot_width == pytest.approx(.55, abs=.001)
    assert layout.yaxis.scaleanchor == 'x' and layout.yaxis.scaleratio == 1
    assert layout.xaxis.range == (0, 20) and layout.yaxis.range == (-5.5, 5.5)
    assert layout.meta == figure.layout.meta and layout.shapes == figure.layout.shapes
    assert [annotation.text for annotation in layout.annotations] == [f'G{i}' for i in range(1, 7)]
    assert result.data[0].marker.cmax == 2.375
    assert result.data[0].marker.color == figure.data[0].marker.color
    assert figure.to_json() == original

    tall = go.Figure(figure)
    tall.update_yaxes(range=[-40, 40])
    tall_layout = prepare_print_figure(tall, {'kind': 'slab_plan'}, compact=True).figure.layout
    assert tall_layout.height <= 1430
    assert tall_layout.yaxis.range == (-40, 40)
    assert tall_layout.yaxis.scaleanchor == 'x'
