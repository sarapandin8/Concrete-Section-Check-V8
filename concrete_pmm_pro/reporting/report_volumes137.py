"""Main calculation volume and traceable appendix records."""
from copy import copy
from io import BytesIO
from docx import Document
from docx.shared import Pt


def main_volume(report):
    """Keep a complete original available for appendix/evidence generation."""
    from .compact_calculations import calculation_plan
    main = copy(report)
    main.chapters = []
    for chapter in report.chapters:
        body = copy(chapter)
        # Small input schedules explain the model. Station runs belong in the appendix.
        body.tables = [table for table in chapter.tables
                       if list(table.data.columns) == ['Parameter', 'Value']
                       and len(table.data) <= 10][:1]
        methods = {}
        body.calculations = []
        _, traces = calculation_plan(chapter.calculations, chapter.number)
        contexts = set()
        for calc, trace in zip(chapter.calculations, traces):
            record = chapter.worksheets.get(trace.context)
            status = str(getattr(record, 'status', '')).upper()
            priority = 2 if 'FAIL' in status else 1 if 'REVIEW' in status else 0
            previous = methods.get(trace.method.id)
            if previous is None or priority > previous[0]:
                methods[trace.method.id] = (priority, calc, trace.context)
        for _, calc, context in methods.values():
            body.calculations.append(calc)
            contexts.add(context)
        body.worksheets = {key: value for key, value in chapter.worksheets.items() if key in contexts}
        body.notes = list(dict.fromkeys(chapter.notes))
        if chapter.tables or chapter.calculations:
            body.notes.append(f"Supporting tables and calculation records: Appendix A, Chapter {chapter.number}.")
        main.chapters.append(body)
    return main


def appendix_guide(report, register):
    doc = Document()
    doc.styles['Normal'].font.size = Pt(10)
    doc.add_heading('Appendix A • Analysis records', 0)
    doc.add_paragraph(report.metadata.report_title)
    doc.add_paragraph(f"{report.metadata.project_name or 'Project'}  |  {report.code}  |  {report.status}")
    doc.add_paragraph('Table files are indexed by chapter below. Each CSV retains the source columns, units and row order.')
    for chapter in report.chapters:
        doc.add_heading(f'{chapter.number}  {chapter.title}', 1)
        for item in register:
            if item['chapter'] == chapter.number:
                doc.add_paragraph(f"{item['file'].split('/')[-1]}   {item['title']} ({item['rows']:,} rows)")
        for calc in chapter.calculations:
            doc.add_heading(calc.title, 3)
            for line in (calc.reference, calc.formula, calc.substitution, calc.result):
                if line:
                    doc.add_paragraph(str(line))
    stream = BytesIO()
    doc.save(stream)
    return stream.getvalue()
