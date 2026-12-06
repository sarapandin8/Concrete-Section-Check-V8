"""Main calculation volume and traceable appendix records."""
from copy import copy
from io import BytesIO
from docx import Document
from docx.shared import Pt


def essential_tables(chapter):
    """Small input/decision schedules retained beside equations, never raw station runs."""
    from dataclasses import replace
    by_title = {t.title: t for t in chapter.tables}
    base = [t for t in chapter.tables if list(t.data.columns)==['Parameter','Value'] and len(t.data)<=10][:1]
    n = chapter.number
    if n == 1:
        material = by_title.get('1.2 Material properties')
        if material is not None:
            cols = material.data
            # Material strengths/moduli are substantive report inputs, not raw result rows.
            selected = cols.loc[cols['Parameter'].isin(['fc_MPa','fy_MPa','fpu_MPa','fpy_MPa','E_MPa','Ec_MPa','Es_MPa','Ep_MPa'])]
            if 0 < len(selected) <= 12:
                base.append(replace(material, data=selected.copy(deep=False)))
        strand = by_title.get('1.2a Pretensioned girder strand properties')
        if strand is not None:
            base.append(strand)
    elif n == 2:
        system=by_title.get('2.1 Structural system')
        if system is not None:
            keys=['Section preset','span length m','girder spacing m','number of girders','concrete unit weight kN m3',
                  'tributary width m','lifting distance m','lifting point ratio','lifting impact factor']
            selected=system.data.loc[system.data['Parameter'].isin(keys)]
            if not selected.empty:
                base=[replace(system,data=selected.copy(deep=False))]
    elif n == 3:
        prop=by_title.get('3.2 Gross properties of the Section Builder polygon')
        if prop is not None:base=[prop]
    elif n == 4:
        base = [t for t in chapter.tables if t.title.startswith(('4.0 ', '4.0a ', '4.0b ', '4.0c ', '4.0d '))]
    elif n in (6,7,8,9,10):
        title = {6:'Stored ULS checks by member',7:'Stored ULS checks by member',8:'8.1 Governing stress by stage',
                 9:'9.1 Deflection and camber checks',10:'10.1 Deck component checks'}[n]
        table=by_title.get(title)
        if table is not None and 0<len(table.data)<=12 and len(table.data.columns)<=10:
            base=[table]
    return base


def main_volume(report):
    """Keep a complete original available for appendix/evidence generation."""
    from .compact_calculations import calculation_plan
    main = copy(report)
    main.chapters = []
    for chapter in report.chapters:
        body = copy(chapter)
        # Small input schedules explain the model. Station runs belong in the appendix.
        body.tables = essential_tables(chapter)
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
