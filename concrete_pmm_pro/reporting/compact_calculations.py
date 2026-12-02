"""Group presentation records without recomputing or combining source actions."""
from dataclasses import dataclass
import re

import pandas as pd


@dataclass(frozen=True)
class Method:
    id: str
    formula: str
    reference: str


@dataclass(frozen=True)
class Trace:
    method: Method
    title: str
    context: str
    label: str
    continuation: str
    substitution: str
    result: str


def split_formula(formula):
    """Keep every source character and split only an equality continuation."""
    assignments = list(re.finditer(r'(?<![<>=!≤≥≠])=(?!=)', formula))
    if assignments and '≈' in formula[:assignments[0].start()] and ';' not in formula[:assignments[0].start()]:
        index = assignments[0].start()
        return formula[:index], formula[index:]
    if len(assignments) >= 2:
        index = assignments[1].start()
        prefix = formula[:index]
        if not re.search(r'[;\n]|\b(?:with|where|using|when|adopted|raw)\b', prefix, re.I):
            return prefix, formula[index:]
    return formula, ''


def calculation_plan(calculations, chapter):
    methods, lookup, traces = [], {}, []
    for calc in calculations:
        formula, continuation = split_formula(calc.formula)
        key = (formula, calc.reference)
        if key not in lookup:
            method = Method(f'F{chapter}.{len(methods)+1}', formula, calc.reference)
            methods.append(method)
            lookup[key] = method
        context, label = calc.title.rsplit(' | ', 1) if ' | ' in calc.title else (calc.title, 'Check')
        traces.append(Trace(lookup[key], calc.title, context, label, continuation, calc.substitution, calc.result))
    return methods, traces


def combined_stress_components(tables):
    selected, records = [], []
    for index, table in enumerate(tables):
        match = re.match(r'^(.+?) stress components at x=.+ m$', table.title)
        data = table.data
        if (match and list(data.columns) == ['Parameter', 'Value']
                and data['Parameter'].is_unique):
            parameters = set(data['Parameter'])
            if 'Stage' in parameters or not {'Case Name', 'Station x (m)'}.issubset(parameters):
                continue
            selected.append(index)
            records.append({'Stage': match[1], **dict(data.itertuples(index=False, name=None))})
    if len(records) < 2:
        return {}, set()
    data = pd.DataFrame(records)
    identity = [key for key in ('Stage', 'Case Name', 'Station x (m)') if key in data]
    data = data[[*identity, *(column for column in data if column not in identity)]]
    data.attrs['report_repeat_columns'] = identity
    data.attrs['report_keep_all'] = True
    return {selected[0]: data}, set(selected[1:])


def source_audit_table(title):
    return bool(re.fullmatch(r'10\.(?:0 Imported deck source tables|3 Source coverage|4 Excluded source records)', title))


def shared_development_tables(tables, contexts):
    """Share only identical development traces and identify each matching case."""
    groups = []
    for index, table in enumerate(tables):
        kind = next((kind for kind in ('strand development trace', 'ordinary bar development trace')
                     if table.title.endswith(' ' + kind)), None)
        if kind is None:
            continue
        context = table.title[:-len(kind)-1]
        if context not in contexts:
            continue
        for group in groups:
            original = tables[group['indices'][0]]
            try:
                same = (group['kind'] == kind and original.source == table.source
                        and original.data.attrs == table.data.attrs and original.data.equals(table.data))
            except (ValueError, TypeError):
                same = False
            if same:
                break
        else:
            group = {'kind': kind, 'indices': [], 'cases': []}
            groups.append(group)
        group['indices'].append(index)
        group['cases'].append(contexts[context])
    replacement, consumed = {}, set()
    for group in groups:
        first, *duplicates = group['indices']
        if duplicates:
            replacement[first] = group['kind'].capitalize() + ' | ' + ', '.join(dict.fromkeys(group['cases']))
            consumed.update(duplicates)
    return replacement, consumed
