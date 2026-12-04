"""Compact presentation of source identities; engineering values stay intact."""
from contextlib import contextmanager
from contextvars import ContextVar
import re

_CURRENT = ContextVar('report_text', default=None)
_CASE = re.compile(
    r'(?P<object>[\w.-]+)\s*/\s*(?P<member>[^/\n;|=]+?)\s*/\s*'
    r'(?P<file>[^/\n;|=]+?\.(?:xlsx|xlsm|xls|csv))\s*\[(?P<sha>[0-9a-fA-F]{4,64})\]\s*/\s*'
    r'(?P<object2>[\w.-]+)\s*/\s*(?P<member2>[^/\n;|=]+?)\s*/\s*'
    r'(?P<case>[^/\n;|=]+?)\s*/\s*(?P<type>Combination|Linear Static|Nonlinear Static|Moving Load)\s*/\s*'
    r'(?P<table>[^/\n;|=]+?)\s*/\s*(?P<step>Max|Min|Step|Last|Single)\s*/\s*'
    r'(?P<position>Before|After|At)\s*/\s*set\s*(?P<set>\d+)', re.I)


class ReportText:
    def __init__(self):
        self.sources = {}

    def shorten(self, text):
        def replace(match):
            g = {k:v.strip() for k,v in match.groupdict().items()}
            if g['object'] != g['object2'] or g['member'] != g['member2']:
                return match.group()  # unfamiliar identity: never guess
            key = tuple(g[k] for k in ('object','member','file','sha','type','table'))
            if key not in self.sources:
                self.sources[key] = f'S{len(self.sources)+1:02d}'
            return f"{g['case']} · {g['step']}/{g['position']} · set {g['set']} [{self.sources[key]}]"
        return _CASE.sub(replace, str(text))

    def records(self):
        return [{'Source':label, 'Member':k[1], 'Object':k[0], 'File':k[2],
                 'SHA256':k[3], 'Case type':k[4], 'Table':k[5]} for k,label in self.sources.items()]


@contextmanager
def compact_text(enabled=True):
    value = ReportText() if enabled else None
    token = _CURRENT.set(value)
    try:
        yield value
    finally:
        _CURRENT.reset(token)


def present_text(value):
    formatter = _CURRENT.get()
    return formatter.shorten(value) if formatter else str(value)


def source_aliases():
    formatter = _CURRENT.get()
    return formatter.records() if formatter else []


def redundant_span_table(title):
    return bool(re.match(r'^(?:(?:Flexure|Shear|Torsion|Shear \+ Torsion) along span for |[\d.]+ ULS actions for )', str(title)))


_SOURCE_FIELDS = {'source file','source sheet','source excel row','source member',
    'source outputcase','source lctype','source casetype','source steptype','source sha256'}


def parameter_rows(data):
    return data.loc[~data['Parameter'].astype(str).str.lower().isin(_SOURCE_FIELDS)]


_UNIT_PATTERN = r'1/m|MPa|GPa|kN[· -]m|kN[/ ]m[³3]|kN|N|mm[²³⁴234]?|m[²³23]?|%'
_PAREN_UNIT = re.compile(rf'^(.+) \(({_UNIT_PATTERN})\)$')
_SUFFIX_UNIT = re.compile(rf'^(.+?) ({_UNIT_PATTERN})$')
_UNIT_DISPLAY = {'kN-m': 'kN·m', 'kN m': 'kN·m', 'kN m3': 'kN/m³', 'kN/m3': 'kN/m³',
                 'mm2': 'mm²', 'mm3': 'mm³', 'mm4': 'mm⁴', 'm2': 'm²', 'm3': 'm³'}


_PARAMETER_LABELS = {
    'span_length_m': 'Span length (m)', 'fc_mpa': 'Concrete strength (MPa)',
    'fci_mpa': 'Concrete strength at transfer (MPa)',
    'fy_mpa': 'Reinforcement yield strength (MPa)', 'ep_mpa': 'Prestressing steel modulus (MPa)',
    'fpu_mpa': 'Prestressing steel ultimate strength (MPa)',
    'fpy_mpa': 'Prestressing steel yield strength (MPa)',
    'relative_humidity_percent': 'Relative humidity (%)',
    'anchor_set_mm': 'Anchorage set (mm)', 'wobble_per_m': 'Wobble coefficient (1/m)',
}


def parameter_fields(label, value):
    """Extract explicit units, leaving unfamiliar field names intact."""
    label = _PARAMETER_LABELS.get(label.casefold().replace(' ', '_'), label)
    match = _PAREN_UNIT.fullmatch(label) or _SUFFIX_UNIT.fullmatch(label)
    if match:
        label, unit = match.groups()
        return label, value, _UNIT_DISPLAY.get(unit, unit)
    return label, value, ''


def section_input_group(label):
    """Group the Section Builder's named I-girder inputs for Word display."""
    key = label.lower()
    if re.fullmatch(r'[bdtc]\d+', key) or key == 'girder length':
        return 'Girder geometry'
    if key in {'ebeam', 'edeck', 'girder fc', 'deck fc'}:
        return 'Concrete properties'
    if key.startswith('deck long rebar '):
        return 'Deck longitudinal reinforcement'
    if (key in {'tslab', 'girder spacing', 'deck overhang', 'composite enabled'}
            or key == 'be' or key.startswith('be ')):
        return 'Deck and effective width'
    return 'Other section inputs'


def concise_parameters(text):
    # These metadata fields are recorded once in the source register. Numeric
    # action fields (e.g. Source Mux kN-m) and concurrency gates remain visible.
    parts = str(text).split('; ')
    return '; '.join(p for p in parts if p.split(' = ',1)[0].lower() not in _SOURCE_FIELDS)


def compact_note(text):
    """Remove export instructions, retaining engineering conditions and gates."""
    text = str(text)
    if text.startswith('Governing rows:'):
        count = re.match(r'Governing rows:\s*([\d,]+) of ([\d,]+)', text)
        return f'Governing results: {count[1]}/{count[2]} rows.' if count else ''
    if text.startswith(('Compact calculation report:', 'Complete row identities and full precision',
                        'Design code references and project criteria are shown beside')):
        return ''
    return concise_parameters(text)


def compact_figure_labels(figure):
    if figure.layout.title.text:
        figure.layout.title.text = present_text(figure.layout.title.text)
    for annotation in figure.layout.annotations:
        if annotation.text:
            annotation.text = present_text(annotation.text)
    for trace in figure.data:
        if trace.name:
            trace.name = present_text(trace.name)
    return figure


def compact_existing_word(source, destination):
    """Create a readable copy of a supplied report; preserve math and drawings.

    This is presentation cleanup, not a source-currency or engineering recheck.
    """
    from docx import Document
    from docx.oxml.ns import qn
    from . import bg40_template as reference
    document = Document(source)
    with compact_text() as formatter:
        # These station tables repeat the full-span graphs and the following
        # governing calculations. Keep the governing inputs and all figures.
        if document.inline_shapes:
            for table in list(document.tables):
                previous = table._tbl.getprevious()
                if previous is not None and previous.tag == qn('w:p'):
                    title = ''.join(n.text or '' for n in previous.iter(qn('w:t')))
                    if redundant_span_table(title):
                        parent = table._tbl.getparent()
                        following = table._tbl.getnext()
                        parent.remove(previous)
                        parent.remove(table._tbl)
                        while following is not None and following.tag == qn('w:p'):
                            text = ''.join(n.text or '' for n in following.iter(qn('w:t')))
                            if not text.startswith(('Source: ', 'Governing rows:', 'Governing results:')):
                                break
                            node = following
                            following = following.getnext()
                            parent.remove(node)
        for paragraph in list(document.element.body.iter(qn('w:p'))):
            nodes = list(paragraph.iter(qn('w:t')))
            old = ''.join(n.text or '' for n in nodes)
            new = '' if old.startswith('Source: ') else compact_note(old)
            new = formatter.shorten(new)
            if new == old:
                continue
            if not new and not any(paragraph.iter(qn('w:drawing'))) and not any(
                    paragraph.iter('{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath')):
                parent = paragraph.getparent()
                if parent.tag != qn('w:tc') or len(parent.findall(qn('w:p'))) > 1:
                    parent.remove(paragraph)
                    continue
            if nodes:
                nodes[0].text = new
                for node in nodes[1:]:
                    node.text = ''
        if formatter.sources:
            p = reference.heading(document, 'Source identities', 2)
            p.paragraph_format.keep_with_next = True
            for row in formatter.records():
                p = document.add_paragraph()
                p.add_run(f"{row['Source']}: {row['Object']} / {row['Member']} / {row['File']} [{row['SHA256']}]; {row['Table']}")
                reference.paragraph_format(p)
    document.save(destination)
