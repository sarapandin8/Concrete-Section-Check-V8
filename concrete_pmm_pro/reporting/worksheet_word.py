"""Compact Word worksheet layout and native math for stored calculation traces."""
import re
import textwrap

from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

from . import bg40_template as reference
from .report_text import parameter_fields, present_text, section_input_group


_SYMBOLS = {
    'σtotal': ('σ', 'total'), 'σexternal': ('σ', 'ext'), 'σprestress': ('σ', 'ps'),
    "f'c": ("f'", 'c'), 'εs': ('ε', 's'), 'de': ('d', 'e'), 'dv': ('d', 'v'),
    'bv': ('b', 'v'), 'fy': ('f', 'y'), 'Vu': ('V', 'u'), 'vu': ('v', 'u'),
    'Vc': ('V', 'c'), 'Vs': ('V', 's'), 'Vp': ('V', 'p'), 'Vn': ('V', 'n'),
    'Tu': ('T', 'u'), 'Tn': ('T', 'n'), 'Mn': ('M', 'n'), 'Mu': ('M', 'u'),
    'Nu': ('N', 'u'), 'Av': ('A', 'v'), 'At': ('A', 't'), 'As': ('A', 's'),
    'Aps': ('A', 'ps'), 'Ao': ('A', 'o'), 'ph': ('p', 'h'), 'smax': ('s', 'max'),
}
_NUMBER = r'-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?'
_SYMBOL = '|'.join(sorted((re.escape(s) for s in _SYMBOLS), key=len, reverse=True))
_MATH = re.compile(r'(?P<abs>\|(?P<abs_body>[^|\n;=]+)\|)'
                   rf'|(?P<root>√(?P<radicand>\s*(?:{_NUMBER}|f\x27c)))'
                   rf'|(?P<fraction>(?<![\w.,])(?P<num>{_NUMBER})\s*/\s*(?P<den>{_NUMBER})(?![\w.,]))'
                   rf'|(?P<symbol>(?<![a-zA-Z0-9])(?:{_SYMBOL})(?![a-zA-Z0-9]))')
_UNIT_SPACE = re.compile(r'(?<=[\d)]) (?=(?:kN(?:[·-]m)?|N|MPa|mm(?:²(?:/mm)?)?|m|deg)(?![\w/]))')


def _element(parent, tag, **attributes):
    node = OxmlElement(tag)
    for key, value in attributes.items():
        node.set(qn(key.replace('__', ':')), str(value))
    parent.append(node)
    return node


def _math_run(parent, value):
    run = _element(parent, 'm:r')
    _element(_element(run, 'm:rPr'), 'm:sty', m__val='p')
    text = _element(run, 'm:t')
    text.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
    text.text = value


def _symbol(parent, value):
    if value not in _SYMBOLS:
        _math_run(parent, value)
        return
    base, index = _SYMBOLS[value]
    sub = _element(parent, 'm:sSub')
    _math_run(_element(sub, 'm:e'), base)
    _math_run(_element(sub, 'm:sub'), index)


def math_content(math, text):
    """Typeset unambiguous source tokens without changing values or operations."""
    end = 0
    for match in _MATH.finditer(text):
        if match.start() > end:
            _math_run(math, text[end:match.start()])
        if match['abs']:
            delim = _element(math, 'm:d')
            props = _element(delim, 'm:dPr')
            _element(props, 'm:begChr', m__val='|')
            _element(props, 'm:endChr', m__val='|')
            math_content(_element(delim, 'm:e'), match['abs_body'])
        elif match['root']:
            root = _element(math, 'm:rad')
            _element(_element(root, 'm:radPr'), 'm:degHide', m__val='1')
            _element(root, 'm:deg')
            _symbol(_element(root, 'm:e'), match['radicand'].strip())
        elif match['fraction']:
            fraction = _element(math, 'm:f')
            _math_run(_element(fraction, 'm:num'), match['num'])
            _math_run(_element(fraction, 'm:den'), match['den'])
        else:
            _symbol(math, match['symbol'])
        end = match.end()
    if end < len(text):
        _math_run(math, text[end:])


def text_line(container, text, *, bold=False, after=3, before=0, size=None):
    paragraph = container.add_paragraph()
    return format_line(paragraph, text, bold=bold, after=after, before=before, size=size)


def format_line(paragraph, text, *, bold=False, after=3, before=0, size=None):
    run = paragraph.add_run(present_text(text))
    reference.paragraph_format(paragraph)
    run.bold = bold
    if size is not None:
        run.font.size = Pt(size)
    paragraph.paragraph_format.space_after = Pt(after)
    paragraph.paragraph_format.space_before = Pt(before)
    paragraph.paragraph_format.line_spacing = 1.05
    return paragraph


def note_parts(text):
    """Keep source wording while separating long notes at their own boundaries."""
    chunks = re.split(r'\s+(?=Selected case control \(D/C\):|All cases:|Model span |Debond length references:)', text)
    for chunk in chunks:
        if chunk.startswith('Debond length references: '):
            records = [re.fullmatch(r'([\d.]+) mm from (left|right) end', item)
                       for item in chunk.removeprefix('Debond length references: ').removesuffix('.').split(', ')]
            if all(records):
                yield 'Debond length references'
                for side in ('left', 'right'):
                    values = [record[1] for record in records if record[2] == side]
                    if values:
                        yield f'{side.title()} end (mm)  ' + ', '.join(values)
                continue
        if len(chunk) > 140:
            yield from re.split(r'(?<=[.!?])\s+(?=[A-Z][a-z])|(?<=;)\s+(?=[A-Za-z]{2,}\s)', chunk)
        elif chunk:
            yield chunk


def note_lines(container, text):
    last = None
    for chunk in note_parts(text):
        last = text_line(container, chunk, size=9, after=2)
        last.paragraph_format.keep_together = len(chunk) <= 400
    return last


def reference_parts(value):
    """Separate code labels from prose qualifications in known source formats."""
    parts = re.split(r';\s+(?=[A-Za-z])|(?= for (?:section|solid sections)\b'
                     r'| resistance-factor branch\b| and following K provisions\b)',
                     value, maxsplit=1)
    if len(parts) == 2:
        return parts[0].strip(), parts[1].strip()
    return ('', value) if len(value) > 82 else (value, '')


def _trace_math(cell, value, *, substituted, width, label=''):
    if not value:
        return
    if ('from one physical row/case' in value or value.strip() == 'lower bound'
            or value.startswith(('Physical zone;', 'Standalone Torsion does not replace'))):
        p = cell.paragraphs[0] if not cell.paragraphs[0]._p.xpath('.//m:oMath | .//w:t') else cell.add_paragraph()
        format_line(p, value, size=9, after=0)
        return
    expression, _, explanation = value.partition('; actual Vu in')
    # A numeric fraction is a single editable object even at a line break.
    expression = _MATH.sub(lambda m: re.sub(r'\s', '\u00a0', m[0]) if m['fraction'] else m[0], expression)
    expression = re.sub(r'(?:(?<=[×−≤≥;])|(?<=[^Ee]\+))(?=\S)', ' ', expression)
    expression = re.sub(r'(?<![!<>=])=(?=[^=\s])', '= ', expression)
    expression = re.sub(r'(?<=\w) ?= (?=-?\d)', lambda m: m[0].replace(' ', '\u00a0'), expression)
    expression = _UNIT_SPACE.sub('\u00a0', expression)
    lines = textwrap.wrap(expression, width=width, initial_indent=' '*len(label),
                          break_long_words=False, break_on_hyphens=False)
    for index, line in enumerate(lines):
        p = cell.paragraphs[0] if not cell.paragraphs[0]._p.xpath('.//m:oMath | .//w:t') else cell.add_paragraph()
        reference.paragraph_format(p, 'equation')
        p.paragraph_format.left_indent = Pt(0)
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        if index == 0 and label:
            tag = p.add_run(label + '  ')
            tag.font.size = Pt(8)
            tag.font.color.rgb = RGBColor.from_string('495968')
        math = _element(p._p, 'm:oMath')
        math_content(math, line.lstrip())
        for run in math.iter(qn('m:r')):
            style = _element(run, 'w:rPr')
            run.insert(1, style)
            if substituted:
                _element(style, 'w:color', w__val='174577')
            _element(style, 'w:sz', w__val='20')
    if explanation:
        text_line(cell, 'actual Vu in' + explanation, size=9, after=0)


def calculation_grid(doc, traces, *, defer_notes=False, context_id=""):
    """Align each recorded equation, substitution and result in one row."""
    if not traces:
        return []
    section = doc.sections[0]
    width = section.page_width - section.left_margin - section.right_margin
    fractions = (.27, .53, .20)
    table = grid(doc, ('Check / code basis', 'Equation and substituted values', 'Stored result'),
                 [('', '', '')] * len(traces), width, fractions)
    notes = []
    line_width = int((width * fractions[1]/12700 - 10) / 6.1)
    for index, (row, trace) in enumerate(zip(table.rows[1:], traces, strict=True), 1):
        check, math, result = row.cells
        for cell in row.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        label = trace.title if trace.label == 'Check' else trace.label
        label = re.sub(r'^\d+\w*\s*·\s*', '', label)
        basis, detail = reference_parts(trace.method.reference)
        step_id = f'{context_id}-{index:02d}' if context_id else f'{index:02d}'
        marker = '*' if detail else ''
        format_line(check.paragraphs[0], f'{step_id}{marker}  {label}', bold=True, size=9, after=1)
        if basis:
            text_line(check, basis, size=8.5, after=0)
        if detail:
            notes.append(f'{step_id}*  {detail}')
        _trace_math(math, trace.method.formula, substituted=False, width=line_width)
        _trace_math(math, trace.continuation, substituted=True, width=line_width, label='Subst.')
        _trace_math(math, trace.substitution, substituted=True, width=line_width,
                    label='' if trace.continuation else 'Subst.')
        for j, value in enumerate(trace.result.split('; ') if trace.result else ('—',)):
            p = result.paragraphs[0] if j == 0 else result.add_paragraph()
            format_line(p, _UNIT_SPACE.sub('\u00a0', re.sub(r'(?<![<>≤≥!])=(?![=])', ' = ', value)), bold=True, size=9, after=0)
            if len(value) <= 23:
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    if not defer_notes:
        if notes:
            text_line(doc, 'Code reference notes', bold=True, size=9, before=3).paragraph_format.keep_with_next = True
        for note in notes:
            note_lines(doc, note)
    return notes


def _widths(table, width, fractions):
    table.autofit = False
    for column, fraction in zip(table.columns, fractions, strict=True):
        column.width = int(width * fraction)
    for row in table.rows:
        _element(row._tr.get_or_add_trPr(), 'w:cantSplit')
        for cell, column in zip(row.cells, table.columns, strict=True):
            cell.width = column.width


def grid(container, headers, rows, width, fractions, *, inset=False):
    table = container.add_table(rows=len(rows)+1, cols=len(fractions))
    reference.table_properties(table)
    table.autofit = False
    total_width = table._tbl.tblPr.find(qn('w:tblW'))
    total_width.set(qn('w:type'), 'dxa')
    total_width.set(qn('w:w'), str(round(width/635)))
    for i, (row, values) in enumerate(zip(table.rows, (headers, *rows), strict=True)):
        for j, (cell, value) in enumerate(zip(row.cells, values)):
            cell.text = present_text(value)
            reference.cell_format(cell, i == 0)
            margins = cell._tc.tcPr.find(qn('w:tcMar'))
            for edge in ('w:top', 'w:bottom'):
                margins.find(qn(edge)).set(qn('w:w'), '34')
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.keep_with_next = i == 0
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else WD_ALIGN_PARAGRAPH.CENTER
            for run in p.runs:
                run.font.size = Pt(9)
                if value in {'PASS', 'FAIL'}:
                    run.bold = True
                    run.font.color.rgb = RGBColor.from_string('24664C' if value == 'PASS' else 'A4262C')
    _widths(table, width, fractions)
    if not inset:
        _element(table.rows[0]._tr.get_or_add_trPr(), 'w:tblHeader')
    return table


_PARAMETER_HEADERS = ('Parameter', 'Value', 'Unit')


def parameter_grids(doc, rows, *, section_inputs=False):
    """Place short values side by side and give longer settings the full width."""
    section = doc.sections[0]
    width = section.page_width - section.left_margin - section.right_margin
    groups = {}
    for name, value in rows:
        name, value, unit = parameter_fields(str(name), present_text(value))
        group = section_input_group(name) if section_inputs else ''
        if group == 'Deck longitudinal reinforcement':
            name = name[len('deck long rebar '):]
            if name == 'credit positive mn':
                name = 'Credit toward positive Mn'
        groups.setdefault(group, []).append((name, value, unit))
    for group, records in groups.items():
        if group:
            title = text_line(doc, group, bold=True, size=9, before=3, after=1)
            title.paragraph_format.keep_with_next = True
        short = [row for row in records if len(row[0]) <= 34 and len(row[1]) <= 20 and '\n' not in row[1]]
        if len(short) >= 4:
            pairs = [left + right for left, right in zip(short[::2], short[1::2] + [('', '', '')])]
            _parameter_grid(doc, pairs, width, paired=True)
            paired_records = set(short)
            records = [row for row in records if row not in paired_records]
        if records:
            _parameter_grid(doc, records, width, paired=False)


def _parameter_grid(doc, rows, width, *, paired):
    headers = _PARAMETER_HEADERS * (2 if paired else 1)
    fractions = (.245, .17, .085) * 2 if paired else (.36, .55, .09)
    table = grid(doc, headers, rows, width, fractions)
    for row in table.rows[1:]:
        for index, cell in enumerate(row.cells):
            role = index % 3
            paragraph = cell.paragraphs[0]
            if role == 0:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            elif role == 1:
                value = paragraph.text
                numeric = re.fullmatch(r'[+−-]?[\d,.]+(?:[eE][+-]?\d+)?', value)
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT if numeric else WD_ALIGN_PARAGRAPH.LEFT
                chunks = list(note_parts(value))
                if len(chunks) > 1:
                    paragraph.runs[0].text = chunks[0]
                    for chunk in chunks[1:]:
                        text_line(cell, chunk, size=9, after=1)


def input_panel(doc, record, draw=None):
    """The right cell is reserved for a verified figure belonging to this case."""
    if not record or not (record.inputs or draw):
        return
    section = doc.sections[0]
    width = section.page_width - section.left_margin - section.right_margin
    headers = ('Input data', 'Sym.', 'Value', 'Unit')
    if draw:
        rows = record.inputs or (('See calculation below', '—', '—', '—'),)
        table = grid(doc, headers, rows, width, (.22, .075, .13, .115, .46), inset=True)
        for row in table.rows[:-1]:
            for cell in row.cells[:4]:
                cell.paragraphs[-1].paragraph_format.keep_with_next = True
        right = table.cell(0, 4).merge(table.cell(len(rows), 4))
        right.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        title = format_line(right.paragraphs[0], 'Governing section', bold=True, after=0, size=9)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        draw(right, int(width*.38))
    elif record.inputs:
        grid(doc, headers, record.inputs, width, (.39, .15, .28, .18))


def result_panel(doc, record):
    if not record:
        return
    if record.checks:
        section = doc.sections[0]
        width = section.page_width-section.left_margin-section.right_margin
        text_line(doc, 'Design checks', bold=True, before=4).paragraph_format.keep_with_next = True
        checks = grid(doc, ('Check', 'Comparison', 'D/C', 'Stored result'), record.checks, width, (.28, .36, .13, .23))
        for row in checks.rows[:-1]:
            for cell in row.cells:
                cell.paragraphs[0].paragraph_format.keep_with_next = True
    if record.status:
        status = text_line(doc, 'Overall source status  ' + record.status, bold=True, before=5)
        if record.status.upper() != 'PASS':
            status.runs[0].font.color.rgb = RGBColor.from_string('A4262C' if 'FAIL' in record.status.upper() else '8A4900')
        if record.review:
            status.paragraph_format.keep_with_next = True
            for note in record.review:
                note_lines(doc, note)


def section_inset(figure):
    """Show the same stored outline and bars at an equal scale in the worksheet."""
    figure.update_layout(title_text='', showlegend=False, width=720, height=550,
                         margin={'l': 65, 'r': 65, 't': 36, 'b': 34},
                         paper_bgcolor='white', plot_bgcolor='white')
    figure.layout.annotations = tuple(a for a in figure.layout.annotations
                                      if a.yref != 'paper' or a.y is None or a.y >= 0)
    figure.update_xaxes(visible=False, autorange=True, range=None)
    figure.update_yaxes(visible=False, autorange=True, range=None, scaleanchor='x', scaleratio=1)
    return figure
