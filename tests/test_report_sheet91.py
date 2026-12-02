from io import BytesIO

from docx import Document

from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report
from concrete_pmm_pro.reporting.workflow_reports import build_workflow_report
from concrete_pmm_pro.reporting.worksheet_data import worksheet_record
from concrete_pmm_pro.ui.bg40_report import default_metadata
from test_igird_reportcharts8 import calculated_state, no_report_solvers
from test_word_report_export import _one_pixel_png


def test_shear_worksheet_separates_design_checks_from_overall_source_status():
    row = {
        'Case': 'Member A / ULS-2', 'Governing x': 18, 'Status': 'REVIEW',
        'Abs demand kN': 936, 'φVn kN': 1518.98, 'Strength D/C value': .6162,
        'Strength status': 'PASS', 'Detailing status': 'FAIL',
        'Av/s mm2/mm': 1.508, 'Av/s required mm2/mm': .2854, 'Av/s min D/C': .189,
        'Spacing mm': 150, 's max mm': 100, 'Spacing D/C': 1.5,
        'Notes': 'Interface Shear (current: PENDING).',
    }
    worksheet = worksheet_record(row, 'Shear', 'Member A')
    assert worksheet.case == 'Member A / ULS-2'
    assert worksheet.station == '18.000 m'
    assert worksheet.status == 'REVIEW'
    assert worksheet.review == ('Interface Shear (current: PENDING).',)
    assert worksheet.checks == (
        ('Shear strength', '936.00 ≤ 1,518.98 kN', '0.616', 'PASS'),
        ('Minimum Av/s', '1.5080 ≥ 0.2854 mm²/mm', '0.189', '—'),
        ('Maximum spacing', '150.0 ≥ 100.0 mm', '1.500', '—'),
        ('Stirrup detailing', '—', '—', 'FAIL'),
    )


def test_word_worksheet_pairs_each_member_with_its_own_section_and_span(calculated_state, monkeypatch):
    monkeypatch.setattr('concrete_pmm_pro.reporting.bg40_word.plotly_figure_to_png_bytes',
                        lambda *args, **kwargs: (_one_pixel_png(), []))
    with no_report_solvers():
        report = build_workflow_report(calculated_state, default_metadata(calculated_state))
        document = Document(BytesIO(build_bg40_word_report(report, calculated_state, compact=True)))
    chapter = report.chapters[6]
    worksheets = [(context, data) for context, data in chapter.worksheets.items() if data.check == 'Shear']
    assert len(worksheets) == 2
    for context, worksheet in worksheets:
        inset, span = (item for item in report.figure_audit if item['spec'].get('after_label') == context)
        assert inset['spec']['kind'] == 'governing_section'
        assert inset['context']['source_case'] == worksheet.case
        assert inset['context']['station'] == worksheet.station
        assert span['context']['igird_report_case'] == worksheet.case
        assert inset['status'] == span['status'] == 'EMBEDDED'
    panel_tables = [table for table in document.tables
                    if table.rows[0].cells[0].text == 'Input data' and len(table.columns) == 5]
    assert len(panel_tables) >= len(worksheets)
    for table in panel_tables:
        assert tuple(cell.text for cell in table.rows[0].cells[:4]) == ('Input data', 'Sym.', 'Value', 'Unit')
        assert table.cell(0, 4)._tc.xpath('.//w:drawing')
        assert table.cell(0, 4)._tc.xpath('./w:tcPr/w:vMerge')
    assert document._element.xpath('.//m:f')
    assert document._element.xpath('.//m:rad')
    assert document._element.xpath('.//m:sSub')
    grids = [table for table in document.tables if table.rows[0].cells[0].text == 'Check / code basis']
    assert grids
    strength_rows = [row for grid in grids for row in grid.rows[1:]
                     if 'Factored shear resistance' in row.cells[0].text]
    assert len(strength_rows) == len(worksheets)
    for check, equation, result in (row.cells for row in strength_rows):
        assert '5.5.4.2' in check.text
        assert len(equation._tc.xpath('.//m:oMath')) >= 2
        assert equation._tc.xpath('.//m:r/w:rPr/w:color')
        assert 'φVn' in result.text and 'kN' in result.text
