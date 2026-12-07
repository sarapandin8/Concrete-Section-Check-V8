"""A4 calculation report in the supplied BG40 chapter and calculation style."""
from __future__ import annotations

from dataclasses import asdict
from copy import deepcopy
from io import BytesIO, TextIOWrapper
import json
import hashlib
import posixpath
import re
from shutil import copyfileobj
import textwrap
from zipfile import ZipFile, ZIP_DEFLATED

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from lxml import etree

from .bg40_data import CalculationReport, build_report_figure, display, source_signature, VERSION, REFERENCE
from .figure_export import plotly_figure_to_png_bytes, static_image_export_session
from .export_runtime import reclaim_export_memory, check_export_headroom
from .bg40_print import prepare_print_figure
from . import bg40_template as reference
from .word_stream import StreamingWordBody, active_body
from .worksheet_word import calculation_grid, input_panel, note_lines, parameter_grids, result_panel, section_inset, text_line, math_content
from .report_text import compact_text, present_text, source_aliases, compact_note, compact_figure_labels, redundant_span_table, parameter_rows


from .section_stress_compact102 import TITLE as SECTION_STRESS_TITLE, stress_views, stress_method_groups

from .compact_calculations import (
    calculation_plan, combined_stress_components, shared_development_tables, source_audit_table,
)


class ReportFigureError(ValueError):
    """A complete report cannot be offered with missing required figures."""


def _xml(parent, tag, **attrs):
    element = OxmlElement(tag)
    for name, value in attrs.items():
        element.set(qn(name.replace('__', ':')), str(value))
    parent.append(element)
    return element


def _field(paragraph, instruction):
    return _xml(paragraph._p, 'w:fldSimple', w__instr=instruction)


def _defaults(doc, report):
    # The supplied Word document owns these settings. Do not recreate styles.
    _xml(doc.settings._element, 'w:updateFields', w__val='true')
    reference.update_header(doc, report)


def _para(doc, text, *, bold=False, role='body'):
    stream = active_body(doc)
    if stream is not None:
        stream.flush()
    p = doc.add_paragraph()
    p.add_run(present_text(text))
    reference.paragraph_format(p, role)
    if bold:
        for run in p.runs:
            run.bold = True
    p.paragraph_format.widow_control = True
    return p


def _cell_text(cell, value, *, header=False):
    cell.text = present_text(display(value))
    reference.cell_format(cell, header)


def _column_groups(columns, repeat_columns=None):
    if len(columns) <= 7:
        return [columns]
    # Include the physical station independently of the case or stage. Repeat
    # the presentation row ID as well: duplicate case/station rows are valid.
    def first(*keys):
        return next((c for c in columns if str(c).casefold() in keys), None)
    station = first('station x (m)', 'station s (m)', 'station (m)', 'x (m)',
                    'governing x', 'station / point', 'station', 'x', 'x_m')
    case = first('case', 'case name', 'outputcase', 'combo_name', 'load case')
    member = first('member', 'girder', 'stage')
    identity = list(dict.fromkeys(c for c in ['Report row', station, case, member,
                    *(repeat_columns or ())] if c in columns))[:4]
    if not identity:
        identity = [columns[0]]
    others = [c for c in columns if c not in identity]
    size = 7-len(identity)
    return [[*identity, *others[i:i+size]] for i in range(0, len(others), size)]


def _table(doc, data, title, source):
    if data.empty:
        return
    # The ID is a display ordinal, not an Excel/source row number. It is
    # identical across panels even when the input index or station is repeated.
    split = len(data.columns) > 7
    if split and 'Report row' not in data:
        data = data.assign(**{'Report row': range(1, len(data)+1)})
    panels = _column_groups(list(data.columns), data.attrs.get('report_repeat_columns'))
    for panel, columns in enumerate(panels, 1):
        caption = title + (f' — Part {panel} of {len(panels)}' if split else '')
        p = _para(doc, caption, bold=True)
        p.paragraph_format.keep_with_next = True
        table = doc.add_table(rows=1, cols=len(columns))
        reference.table_properties(table)
        table.autofit = False
        weights = []
        for col in columns:
            longest = max(len(str(col)), max((len(display(x)) for x in data[col]), default=0))
            weight = min(3.4, max(.8, (longest ** .5) / 4))
            if str(col).lower() in {'status', 'd/c', 'unit', 'report row'}:
                weight = 1.
            weights.append(weight)
        section = doc.sections[0]
        available = section.page_width - section.left_margin - section.right_margin
        widths = [int(available * w / sum(weights)) for w in weights]
        for col, width in zip(table.columns, widths):
            col.width = width
        header = table.rows[0]
        _xml(header._tr.get_or_add_trPr(), 'w:tblHeader')
        _xml(header._tr.get_or_add_trPr(), 'w:cantSplit')
        for cell, col, width in zip(header.cells, columns, widths):
            cell.width = width
            _cell_text(cell, str(col), header=True)
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.keep_together = True
                paragraph.paragraph_format.line_spacing = 1.0
                for run in paragraph.runs:
                    run.font.size = Pt(9)
                paragraph.paragraph_format.keep_with_next = True
            cell.width = width
        stream = active_body(doc)
        if stream is not None:
            # All rows share the same supplied Word formats. Format one empty
            # prototype, then copy it and change text only (no per-cell XML
            # parsing or full-table cell lookup for every source row).
            prototype = table.add_row()
            _xml(prototype._tr.get_or_add_trPr(), 'w:cantSplit')
            for cell, width in zip(prototype.cells, widths):
                _cell_text(cell, '')
                cell.width = width
            template = deepcopy(prototype._tr)
            table._tbl.remove(prototype._tr)
            def rows():
                stream.table_progress(caption, 0, len(data))
                for count, values in enumerate(zip(*(data[col] for col in columns)), 1):
                    row = deepcopy(template)
                    for cell, value in zip(row.tc_lst, values):
                        run = next(cell.iter(qn('w:r')))
                        run.text = present_text(display(value))
                    yield row
                    if count % 500 == 0 or count == len(data):
                        stream.table_progress(caption, count, len(data))
            stream.write_table(table, rows())
        else:
            for values in data[columns].itertuples(index=False, name=None):
                row = table.add_row()
                _xml(row._tr.get_or_add_trPr(), 'w:cantSplit')
                for cell, value, width in zip(row.cells, values, widths):
                    _cell_text(cell, value)
                    cell.width = width
        if source:
            p = _para(doc, 'Source: ' + source)
            p.paragraph_format.space_after = Pt(9)
            for r in p.runs:
                r.italic = True


def _governing_tables(data):
    """Never rank or compact the already-selected Analysis decision rows."""
    primary_names = ('Member', 'Check', 'Status', 'Case', 'Station / Point', 'x', 'D/C')
    primary = [name for name in primary_names if name in data]
    extra = [name for name in data if name not in primary]
    if len(data.columns) <= 7 or not extra:
        return data, None
    # A stable presentation ID joins the decision table and its supporting fields.
    # Generic and I-girder schemas differ; the latter normally fits on one panel.
    key = 'Report row'
    if key in data or len(primary) > 6:
        return data, None
    indexed = data.assign(**{key: range(1, len(data)+1)})
    main = indexed[[key, *primary]]
    details = indexed[[key, *extra]].copy(deep=False)
    return main, details


def _equation(doc, text, *, compact=False, prefix=''):
    """Native editable Word math, wrapped into physically bounded lines."""
    if not text:
        return
    # Prose such as "from" and "in" is parsed as math syntax by Word/PDF
    # converters. Keep those source explanations as ordinary readable text.
    if ('from one physical row/case' in text or text.strip() == 'lower bound'
            or (compact and text.startswith(('Physical zone;', 'Standalone Torsion does not replace')))):
        _para(doc, (prefix+' ' if prefix else '')+text)
        return
    if '; actual Vu in' in text:
        expression, explanation = text.split('; ', 1)
        _equation(doc, expression, compact=compact, prefix=prefix)
        _para(doc, explanation)
        return
    prototype = doc.add_paragraph()
    reference.paragraph_format(prototype, 'equation')
    if compact:
        prototype.paragraph_format.left_indent = 0
        prototype.paragraph_format.first_line_indent = 0
    section = doc.sections[0]
    available = (section.page_width-section.left_margin-section.right_margin
                 - (prototype.paragraph_format.left_indent or 0)
                 - (prototype.paragraph_format.right_indent or 0)) / 12700
    doc.element.body.remove(prototype._p)
    # Respect the original equation indentation; wrap to its actual text width.
    width = max(24, int(available/8.0)-len(prefix))
    for index,line in enumerate(textwrap.wrap(text, width=width, break_on_hyphens=False)):
        p = doc.add_paragraph()
        reference.paragraph_format(p, 'equation')
        if compact:
            p.paragraph_format.left_indent = 0
            p.paragraph_format.first_line_indent = 0
        if index == 0 and prefix:
            p.add_run(prefix+' ').bold = True
        p.paragraph_format.keep_with_next = True
        math = _xml(p._p, 'm:oMath')
        math_content(math, line)


def _bookmark(heading, number):
    start = OxmlElement('w:bookmarkStart')
    start.set(qn('w:id'), str(number))
    start.set(qn('w:name'), f'bg40_chapter_{number}')
    end = OxmlElement('w:bookmarkEnd')
    end.set(qn('w:id'), str(number))
    heading._p.insert(1 if heading._p.pPr is not None else 0, start)
    heading._p.append(end)


def _worksheet_steps(doc, traces, *, defer_notes=False, context_id=""):
    if not traces:
        return []
    title = text_line(doc, 'Analysis', bold=True, before=5, after=1)
    title.paragraph_format.keep_with_next = True
    if defer_notes:
        title.add_run('   * Code notes and derivations in Appendix C').font.size = Pt(8.5)
    return calculation_grid(doc, traces, defer_notes=defer_notes, context_id=context_id)


def build_bg40_word_report(report: CalculationReport, state, *, include_figures=True,
                          include_appendices=True, require_all_figures=True, progress=None, compact=False):
    with compact_text(compact and include_appendices), static_image_export_session():
        return _build_bg40_word_report(report, state, include_figures=include_figures,
            include_appendices=include_appendices, require_all_figures=require_all_figures,
            progress=progress, compact=compact)


def _build_bg40_word_report(report, state, *, include_figures,
                           include_appendices, require_all_figures, progress, compact=False):
    def notify(message, fraction):
        if progress is not None:
            progress(message, fraction)
    notify('Checking stored report sources', .10)
    if report.signature != source_signature(state, report.metadata):
        raise ValueError('Report evidence is stale. Build the current report package before export.')
    doc = reference.document()
    with StreamingWordBody(doc, progress=lambda message: notify(message,
            .15 + .65 * len(report.figure_audit)/max(1,total_figures))) as body_stream:
        _defaults(doc, report)
        doc.core_properties.title = report.metadata.report_title
        doc.core_properties.subject = report.metadata.project_name or ''
        doc.core_properties.author = report.metadata.prepared_by or ''
        doc.core_properties.identifier = 'CSP:' + VERSION + ':' + report.signature
        report.figure_audit.clear()
        figure_counts = {}
        shared_figure_notes = set()
        source_audits = []
        supporting_records = {}
        total_figures = sum(len(ch.figures) for ch in report.chapters) if include_figures else 0
    
        def unavailable(item, reason, container=None):
            item['reason'] = reason
            if require_all_figures:
                raise ReportFigureError('1 required report figure(s) could not be embedded. '
                    f"Figure {item['number']} {item['title']}: {reason}")
            target = doc if container is None else container
            text_line(target, 'Figure not embedded: ' + item['title'] + '. ' + reason)
    
        def emit_figure(chapter, index, spec, *, container=None, inset_width=None):
            figure_counts[chapter.number] = figure_counts.get(chapter.number, 0) + 1
            number = f'{chapter.number}.{figure_counts[chapter.number]}'
            item = {'chapter': chapter.number, 'number': number,
                    'title': spec['title'], 'spec': spec, 'status': 'UNAVAILABLE'}
            report.figure_audit.append(item)
            # Dense slab maps allocate large temporary geometry/Plotly objects.
            # Do not overlap these allocations with a previous Chromium batch.
            isolated = spec.get('kind') in {'slab_plan', 'slab_profile', 'punching',
                                            'punching_perimeters', 'track_plan'}
            if isolated:
                reclaim_export_memory()
            notify(f"Creating figure {len(report.figure_audit)}/{total_figures}: {spec['title']}",
                   .15 + .65 * (len(report.figure_audit)-1)/max(1,total_figures))
            try:
                figure = build_report_figure(state, spec)
            except (ValueError, TypeError, KeyError, ArithmeticError, AttributeError) as exc:
                unavailable(item, str(exc), container)
                return
            if figure is None:
                unavailable(item, 'Source figure unavailable for the current input context', container)
                return
            presentation = prepare_print_figure(figure, spec, compact=compact)
            if compact and not spec.get('native_figure'):
                compact_figure_labels(presentation.figure)
            if container is not None and not spec.get('native_figure'):
                section_inset(presentation.figure)
            if spec.get('native_figure'):
                from .native_figures99 import figure_digest
                item['analysis_figure_sha256'] = figure_digest(figure)
                item['print_figure_sha256'] = figure_digest(presentation.figure)
                if item['analysis_figure_sha256'] != item['print_figure_sha256']:
                    unavailable(item, 'Native Analysis figure changed before rendering', container)
                    return
            # A direct guard here also covers non-UI exports and allocations
            # made while creating the plot and its print presentation.
            check_export_headroom()
            try:
                data, warnings = plotly_figure_to_png_bytes(presentation.figure, timeout_seconds=60., **({'scale': 2} if spec.get('native_figure') else {}))
            finally:
                if isolated:
                    reclaim_export_memory()
            if data:
                if compact and container is None:
                    new_notes = [note for note in presentation.shared_notes if note not in shared_figure_notes]
                    if new_notes:
                        _para(doc, 'Girder references', bold=True).paragraph_format.keep_with_next = True
                        for note in new_notes:
                            note_lines(doc, note)
                        shared_figure_notes.update(new_notes)
                target = doc if container is None else container
                p = target.add_paragraph()
                reference.paragraph_format(p)
                # Inline drawings need a full line box even when the source body
                # text uses slightly less than single spacing.
                p.paragraph_format.line_spacing = 1.0
                p.paragraph_format.space_before = Pt(1 if container is not None else 4)
                p.paragraph_format.keep_with_next = True
                section = doc.sections[0]
                if container is not None:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                width = inset_width or section.page_width-section.left_margin-section.right_margin
                picture = p.add_run().add_picture(BytesIO(data), width=width)
                picture._inline.docPr.id = body_stream.next_drawing_id()
                picture._inline.docPr.name = f'Picture {picture._inline.docPr.id}'
                meta = dict(figure.layout.meta or {})
                picture._inline.docPr.set('descr', f'Figure {number}: {spec["title"]}')
                item.update(status='EMBEDDED', context=meta, caption=presentation.caption,
                            image_sha256=hashlib.sha256(data).hexdigest())
                if container is not None:
                    text_line(container, f'Figure {number}  Governing section', size=9, after=1)
                    return
                title = _para(doc, f'Figure {number} {spec["title"]}')
                caption_text = presentation.caption
                title.paragraph_format.keep_with_next = bool(caption_text)
                if caption_text:
                    caption = note_lines(doc, caption_text) if compact else _para(doc, caption_text)
                    if spec.get('kind') == 'workflow82' and meta.get('source_cases'):
                        caption.paragraph_format.keep_together = True
                        caption.paragraph_format.keep_with_next = bool(meta.get('source_cases'))
                if meta.get('source_cases'):
                    if compact:
                        import pandas as pd
                        legend = pd.DataFrame(meta['source_cases'].items(), columns=['Curve', 'Stored load case'])
                        _table(doc, legend, 'Load case key', '')
                    else:
                        _para(doc, '; '.join(f'{k}: {v}' for k,v in meta['source_cases'].items()))
            else:
                unavailable(item, ' '.join(warnings) or 'PNG renderer returned no image', container)
        def heading(text, level=1):
            p = reference.heading(doc, text, level)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.keep_together = True
            if compact and level == 1:
                p.paragraph_format.page_break_before = False
                p.paragraph_format.space_before = Pt(12)
                p.paragraph_format.keep_with_next = True
            return p

        def emit_table(data, title, source):
            if not compact:
                _table(doc, data, title, source)
                return
            from .compact_report import compact_rows, grouped_bar_trace, is_parameter_table
            if is_parameter_table(data):
                data = parameter_rows(data) if include_appendices else data
                if not data.empty:
                    _para(doc, title, bold=True).paragraph_format.keep_with_next = True
                    rows = ((key, display(value)) for key, value in data.itertuples(index=False, name=None))
                    parameter_grids(doc, rows, section_inputs=title == '3.1 Section dimensions and composite inputs')
                return
            data, note = ((data, '') if not include_appendices or data.attrs.get('report_keep_all')
                          else compact_rows(grouped_bar_trace(data)))
            _table(doc, data, title, '' if include_appendices else source)
            if note:
                _para(doc, note)

        if not (compact and not include_appendices):
            _para(doc, 'TABLE OF CONTENTS', role='toc')
        for ch in ([] if compact and not include_appendices else report.chapters):
            p = doc.add_paragraph()
            p.style = doc.styles['Heading 2']
            link = _xml(p._p, 'w:hyperlink', w__anchor=f'bg40_chapter_{ch.number}')
            run = _xml(link, 'w:r')
            _xml(run, 'w:t').text = f'Chapter {ch.number}  {ch.title}'
            p.add_run('   ')
            _field(p, f'PAGEREF bg40_chapter_{ch.number} \\h')
        _para(doc, report.metadata.report_title, bold=True)
        _para(doc, report.metadata.project_name or 'Project name not recorded')
        _para(doc, f"Revision {report.metadata.revision} | {report.metadata.report_date or 'Date not recorded'}")
        _para(doc, f"Prepared by: {report.metadata.prepared_by or 'Not recorded'} | Checked by: {report.metadata.checked_by or 'Not recorded'}")
        _para(doc, 'Design code: ' + report.code + ' | Report status: ' + report.status)
        if report.metadata.note:
            note_lines(doc, report.metadata.note) if compact else _para(doc, report.metadata.note)
        if report.workflow_key == 'i_girder' and not compact:
            doc.add_page_break()
        heading('Governing Check Summary', 1)
        control_details = None
        if report.controls.empty:
            _para(doc, 'No stored governing check is available.')
        else:
            if compact and include_appendices:
                main, control_details = _governing_tables(report.controls)
                _table(doc, main, 'Stored governing checks', '')
                if control_details is not None:
                    _para(doc, 'See Appendix B for the decision basis and source details, matched by Report row.')
            else:
                _table(doc, report.controls, 'Stored governing checks', 'Stored Analysis cases and source acceptance gates')
        for warning in report.warnings:
            note_lines(doc, warning) if compact else _para(doc, warning)
        for ch in report.chapters:
            notify(f'Writing chapter {ch.number}: {ch.title}',
                   .15 + .65 * len(report.figure_audit)/max(1,total_figures))
            if report.workflow_key == 'i_girder' and not compact:
                doc.add_page_break()
            chapter_heading = heading(f'Chapter {ch.number} {ch.title}', 1)
            _bookmark(chapter_heading, ch.number)
            status_paragraph = _para(doc, 'Chapter status: ' + ch.status, bold=True)
            if compact:
                status_paragraph.paragraph_format.keep_with_next = True
            seen_notes = set()
            for text in ch.notes:
                text = compact_note(text) if compact else text
                if compact and include_appendices and text.startswith('Slab import package SHA256 set:'):
                    source_audits.append(text)
                    continue
                if text and (not compact or text not in seen_notes):
                    note_lines(doc, text) if compact else _para(doc, text)
                    seen_notes.add(text)
            if not ch.tables and not ch.calculations and not any('Supporting tables and calculation records:' in n for n in ch.notes) and ch.status not in {'NOT APPLICABLE', 'SCOPE REVIEW'}:
                _para(doc, 'No current stored calculation is available for this chapter. Run the corresponding Analysis check before reporting its result.')
            if ch.number == 10 and getattr(ch, 'railway_load_basis', None):
                from .railway_udl145_word import append_section
                append_section(doc, ch.railway_load_basis, include_figures=include_figures, drawing_id=body_stream.next_drawing_id, heading='10.A Railway load basis and U20 equivalent UDL')
            worksheets = getattr(ch, 'worksheets', {})
            groups = {}
            section_stress_tables = {i: stress_views(t.data) for i, t in enumerate(ch.tables)
                                     if t.title == SECTION_STRESS_TITLE} if compact and include_appendices else {}
            # Only use the dedicated presentation if every matched table has
            # the recognized schema and no unrelated calculation is mixed in.
            stress_methods = (stress_method_groups(ch.calculations, worksheets)
                              if len(section_stress_tables) == 1 and all(section_stress_tables.values()) else None)
            if any(spec.get('after_label') for spec in ch.figures):
                stress_methods = None  # retain the original worksheet/figure routing
            if compact and stress_methods is None:
                _, traces = calculation_plan(ch.calculations, ch.number)
                for trace in traces:
                    groups.setdefault(trace.context, []).append(trace)
                for context in worksheets:
                    groups.setdefault(context, [])
            contexts = {name: f'C{ch.number}.{i}' for i, name in enumerate(groups, 1)}
            shared_tables, consumed_development = shared_development_tables(ch.tables, contexts)
            stress_tables, consumed_stress = combined_stress_components(ch.tables) if compact else ({}, set())
            for table_index, table in enumerate(ch.tables):
                if compact and include_appendices and source_audit_table(table.title):
                    source_audits.append(table)
                    continue
                if table_index in consumed_stress or table_index in consumed_development:
                    continue
                if table_index in stress_tables:
                    emit_table(stress_tables[table_index], 'Stress components by stage and station', '')
                    continue
                views = section_stress_tables.get(table_index)
                if views is not None:
                    main, detail = views
                    _table(doc, main, table.title, '')
                    _para(doc, 'All stored points are listed, including non-governing points. '
                          'Stress and applicable limit are as stored; see Appendix C for point eligibility, '
                          'stress components and source fields, matched by Report row.')
                    supporting_records.setdefault(ch.number, []).append((detail, 'Section stress supporting records', table.source))
                    continue
                title = shared_tables.get(table_index, table.title)
                if compact and include_appendices and groups and (
                    title.endswith(' variable definitions') or 'governing source for ' in title
                    or ' development trace' in title.lower() or 'calculation route and acceptance gates' in title
                ):
                    supporting_records.setdefault(ch.number, []).append((table.data, title, table.source))
                    continue
                if compact and include_appendices and include_figures and require_all_figures and ch.figures and ch.calculations and redundant_span_table(table.title):
                    continue
                emit_table(table.data, title, table.source)
            if ch.calculations or groups:
                details_heading = reference.heading(doc, f'{ch.number} Design worksheets' if compact else f'{ch.number} Calculation Details', 2)
                if compact:
                    details_heading.paragraph_format.keep_with_next = True
            emitted = set()
            if stress_methods is not None:
                import pandas as pd
                for index, ((formula, basis), records) in enumerate(stress_methods, 1):
                    _para(doc, f'Method {ch.number}.{index} — Concrete stress', bold=True).paragraph_format.keep_with_next = True
                    _para(doc, 'Reference: ' + basis).paragraph_format.keep_with_next = True
                    # Separate the explanatory ratio from the native stress equation.
                    for expression in formula.split('; '):
                        _equation(doc, expression, compact=True)
                    _table(doc, pd.DataFrame(records, columns=['Trace', 'Case / Point', 'Substituted values', 'Stored result']),
                           'Recorded calculation traces', '')
            for context, steps in groups.items():
                record = worksheets.get(context)
                title = context
                if record and record.member:
                    case = record.case.removeprefix(record.member+' / ')
                    title = ' | '.join(filter(None, (record.check, record.member, case,
                                                       f'x={record.station}' if record.station else '')))
                case_heading = reference.heading(doc, present_text(f"{contexts[context]}  {title}"), 3)
                case_heading.paragraph_format.keep_with_next = True
                if record:
                    context_line = ' · '.join(filter(None, (record.section, record.basis)))
                    if context_line:
                        text_line(doc, context_line, size=9).paragraph_format.keep_with_next = True
                paired = [(i, spec) for i, spec in enumerate(ch.figures, 1)
                          if include_figures and spec.get('after_label') == context and i not in emitted]
                section = next(((i, spec) for i, spec in paired if spec['kind'] == 'governing_section'), None)
                if section and record:
                    i, spec = section
                    def draw(cell, width):
                        emit_figure(ch, i, spec, container=cell, inset_width=width)
                        if record.reinforcement:
                            text_line(cell, record.reinforcement, size=9, after=1)
                    input_panel(doc, record, draw)
                    emitted.add(i)
                else:
                    input_panel(doc, record)
                # Keep complete worksheet numbering and code notes together.
                # Do not split/re-number a subset in another appendix.
                _worksheet_steps(doc, steps, context_id=contexts[context])
                result_panel(doc, record)
                for i, spec in paired:
                    if i not in emitted:
                        emit_figure(ch, i, spec)
                        emitted.add(i)
            for calculation_index, calc in enumerate(ch.calculations if not compact else []):
                p = _para(doc, calc.title, bold=True)
                p.paragraph_format.keep_with_next = True
                p = _para(doc, 'Reference: ' + calc.reference)
                p.paragraph_format.keep_with_next = True
                _equation(doc, calc.formula)
                _equation(doc, calc.substitution)
                _para(doc, 'Result: ' + calc.result, bold=True)
                following = ch.calculations[calculation_index+1].title if calculation_index+1 < len(ch.calculations) else ''
                if include_figures:
                    for index, spec in enumerate(ch.figures, 1):
                        label = spec.get('after_label')
                        if label and spec['kind'] != 'uls' and calc.title.startswith(label) and not following.startswith(label):
                            emit_figure(ch, index, spec)
                            emitted.add(index)
            if include_figures:
                for i, spec in enumerate(ch.figures, 1):
                    if i not in emitted:
                        emit_figure(ch, i, spec)
        if include_appendices:
            if report.workflow_key == 'i_girder' and not compact:
                doc.add_page_break()
            heading('Appendix A Source Register', 1)
            _para(doc, 'Full source records: optional evidence download.')
            cols = ['File', 'Sheet', 'Source SHA256', 'Coupling']
            if not report.sources.empty:
                sources = report.sources
                if compact and 'Member' in sources and any(not isinstance(t,str) and t.title.startswith('10.0 ') for t in source_audits):
                    sources = sources.loc[sources['Member'] != 'Deck slab']
                _table(doc, sources[cols].drop_duplicates(), 'Imported source files', '' if compact else 'Original import metadata')
            else:
                _para(doc, 'No imported source identity is recorded. Input values require source-document review.')
            for item in source_audits:
                if isinstance(item, str):
                    title, _, values = item.partition(': ')
                    _para(doc, title, bold=True).paragraph_format.keep_with_next = True
                    for value in values.split(', '):
                        note_lines(doc, value)
                else:
                    emit_table(item.data, item.title, item.source)
            heading('Appendix B Calculation Provenance', 1)
            _para(doc, 'Layout reference: ' + REFERENCE)
            _para(doc, 'Report version: ' + VERSION)
            _para(doc, 'Stored result signature: ' + report.signature)
            if control_details is not None:
                _table(doc, control_details, 'Governing check source and decision basis', '')
            if not compact:
                _para(doc, 'Design code references and project criteria are shown beside the actual stored calculations. Reference example values have not been copied into the design.')
            if supporting_records:
                heading('Appendix C Worksheet Supporting Records', 1)
                for ch in report.chapters:
                    records = supporting_records.get(ch.number)
                    if not records:
                        continue
                    reference.heading(doc, f'Chapter {ch.number} {ch.title}', 2)
                    _, traces = calculation_plan(ch.calculations, ch.number)
                    ordered = dict.fromkeys([*(t.context for t in traces), *getattr(ch, 'worksheets', {})])
                    if records and any(re.search(r'\bC'+str(ch.number)+r'\.\d+', title) for _,title,_ in records):
                        for index, context in enumerate(ordered, 1):
                            _para(doc, f'C{ch.number}.{index}  {context}')
                    for data, title, source in records or ():
                        emit_table(data, title, source)
            # Collect aliases after *all* captions and supporting tables have
            # been written, so late references also resolve in the document.
            if compact and source_aliases():
                import pandas as pd
                heading('Appendix D Source Identity Key', 1)
                _table(doc, pd.DataFrame(source_aliases()), 'Source identities', '')
            if report.figure_audit and not compact:
                import pandas as pd
                reference.heading(doc, 'Appendix C Figure Register', 1)
                _table(doc, pd.DataFrame([{'Figure':f['number'],'Title':f['title'],
                    'Status':f['status'],'Source context':str((f.get('context') or {}).get('source_case','')),
                    'Note':f.get('reason','')} for f in report.figure_audit]),
                    'Calculation figures', '')
        missing = [f for f in report.figure_audit if f['status'] != 'EMBEDDED']
        if include_figures and require_all_figures and missing:
            names = '; '.join(f"Figure {f['number']} {f['title']}: {f.get('reason', 'source figure unavailable')}"
                             for f in missing)
            raise ReportFigureError(f'{len(missing)} required report figure(s) could not be embedded. {names}')
        # No further charts: reclaim the last worker before packaging Word.
        reclaim_export_memory()
        notify('Saving the complete Word document', .83)
        return body_stream.save()


def _write_json(archive, name, value, *, source_objects=False, **options):
    if source_objects:
        from .source_stream import plain_view
        value = plain_view(value)
    with archive.open(name, 'w') as stream:
        with TextIOWrapper(stream, encoding='utf-8', newline='') as text:
            text.writelines(json.JSONEncoder(ensure_ascii=False, indent=2, **options).iterencode(value))


def _write_csv(archive, name, data):
    with archive.open(name, 'w') as stream:
        with TextIOWrapper(stream, encoding='utf-8-sig', newline='') as text:
            data.to_csv(text, index=False, chunksize=1000)


def _embedded_image_paths(document, *, with_identity=False):
    """Read inline picture identities without constructing a second Word DOM."""
    with document.open('word/_rels/document.xml.rels') as stream:
        relations = etree.parse(stream)
    targets = {node.get('Id'): posixpath.normpath(posixpath.join('word', node.get('Target')))
               for node in relations.getroot()
               if node.get('Target') and node.get('TargetMode') != 'External'}
    inline_tag = '{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}inline'
    blip_tag = '{http://schemas.openxmlformats.org/drawingml/2006/main}blip'
    embed_key = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed'
    with document.open('word/document.xml') as stream:
        # Clear complete paragraphs/tables too; clearing only pictures would
        # still accumulate all of the document's text and table nodes.
        for _, node in etree.iterparse(stream, events=('end',)):
            if node.tag == inline_tag:
                blip = next(node.iter(blip_tag), None)
                if blip is not None:
                    target = targets[blip.get(embed_key)]
                    if with_identity:
                        props = next(node.iter('{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}docPr'), None)
                        yield target, props.get('descr', '') if props is not None else ''
                    else:
                        yield target
            if node.tag in {inline_tag, qn('w:p'), qn('w:tr')}:
                node.clear()
                while node.getprevious() is not None:
                    del node.getparent()[0]


def build_evidence_zip(report, docx_bytes, *, progress=None):
    def notify(message, fraction):
        if progress is not None:
            progress(message, fraction)
    output = BytesIO()
    with ZipFile(output, 'w', ZIP_DEFLATED) as archive:
        notify('Packaging the Word report and source snapshots', 0.)
        archive.writestr('Calculation_Report_BG40.docx', docx_bytes)
        from .report_volumes137 import appendix_guide
        register = []
        for chapter in report.chapters:
            for index, table in enumerate(chapter.tables, 1):
                path = f'Appendix_A/tables/A{chapter.number}-{index:02d}.csv'
                _write_csv(archive, path, table.data)
                register.append(dict(chapter=chapter.number, title=table.title, source=table.source,
                                     rows=len(table.data), file=path))
        archive.writestr('Appendix_A/Appendix_A.docx', appendix_guide(report, register))
        _write_json(archive, 'Appendix_A/Table_index.json', register, default=str)
        _write_csv(archive, 'Source_Register.csv', report.sources)
        _write_csv(archive, 'Governing_Checks.csv', report.controls)
        _write_json(archive, 'ProjectInputSnapshot.json', report.input_snapshot, source_objects=True)
        if report.stored_results:
            _write_json(archive, 'StoredResultSnapshot.json', report.stored_results, source_objects=True, default=str)
        _write_json(archive, 'Figure_Register.json', report.figure_audit, default=str)
        # Extract the exact embedded images, retaining chapter/figure identity.
        embedded = [x for x in report.figure_audit if x['status'] == 'EMBEDDED']
        notify('Copying the exact embedded report figures', .35)
        with ZipFile(BytesIO(docx_bytes)) as document:
            # A production CalculationReport must be tied to the exact exported
            # Word document. Legacy low-level serialization fixtures have no identity.
            strict = isinstance(report, CalculationReport)
            if strict:
                core = etree.fromstring(document.read('docProps/core.xml'))
                identifier = core.findtext('{http://purl.org/dc/elements/1.1/}identifier')
                if identifier != 'CSP:' + VERSION + ':' + report.signature:
                    raise ValueError('Word report source signature or version does not match evidence')
            images = iter(_embedded_image_paths(document, with_identity=True))
            for item in embedded:
                image = next(images, None)
                if image is None:
                    raise ValueError('Figure evidence does not match the complete Word report')
                target, identity = image
                if strict and identity != f"Figure {item['number']}: {item['title']}":
                    raise ValueError('Word figure identity does not match evidence register')
                digest = hashlib.sha256()
                with document.open(target) as source, archive.open(
                        'figures/Figure_' + item['number'].replace('.', '_') + '.png', 'w') as destination:
                    for chunk in iter(lambda: source.read(65536), b''):
                        digest.update(chunk)
                        destination.write(chunk)
                if strict and digest.hexdigest() != item.get('image_sha256'):
                    raise ValueError('Embedded Word figure SHA256 does not match evidence register')
            if next(images, None) is not None:
                raise ValueError('Word report contains an unregistered inline figure')
        for i, (name, data) in enumerate(report.raw_tables.items(), 1):
            notify(f'Packaging source table {i}/{len(report.raw_tables)}',
                   .45 + .45*(i-1)/max(1,len(report.raw_tables)))
            safe = re.sub(r'[^A-Za-z0-9_-]+', '_', name).strip('_')[:115]
            _write_csv(archive, f'tables/{i:03d}_{safe}.csv', data)
        _write_json(archive, 'Calculations.json', [
            {'chapter': c.number, 'title': c.title, 'status': c.status,
             'calculations': [asdict(x) for x in c.calculations]} for c in report.chapters],
            )
        _write_json(archive, 'Worksheets.json', [
            {'chapter': c.number, 'worksheets': {name: asdict(record) for name, record in c.worksheets.items()}}
            for c in report.chapters])
        _write_json(archive, 'Provenance.json', {'version': VERSION,
            'layout_reference': REFERENCE, 'design_code': report.code, 'workflow': report.workflow_key,
            'status': report.status, 'signature': report.signature,
            'word_sha256': hashlib.sha256(docx_bytes).hexdigest(),
            'warnings': report.warnings, 'solver_recalculation': False,
            'full_punching_acceptance': False})
    notify('Source evidence package prepared', 1.)
    return output.getvalue()
