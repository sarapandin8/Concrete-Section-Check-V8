"""Show the member limits and audit finite plotted stations without adding values."""
from collections import defaultdict
from math import isfinite


def _finite(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if isfinite(number) else None


def show_span(figure, length_m, *, select=None, merge_segments=False, strict_model_span=False):
    """Audit selected physical series; reference lines must be excluded by the caller.

    Optional grouping is for split segments of the same quantity, never across
    independent cases. Original trace coordinates, gaps and hover data stay intact.
    """
    length = _finite(length_m)
    if length is None or length <= 0:
        return figure
    tolerance = max(1e-6, length * 1e-8)
    groups = {}
    axis_points = defaultdict(set)
    for index, trace in enumerate(figure.data):
        if trace.type != 'scatter' or trace.x is None or trace.y is None:
            continue
        label = select(trace) if select is not None else str(trace.name or 'Result')
        if not label:
            continue
        axis = trace.xaxis or 'x'
        key = (axis, label, None if merge_segments else index)
        stations, available, trace_indices = groups.setdefault(key, (set(), set(), []))
        trace_indices.append(index)
        for station, value in zip(trace.x, trace.y):
            station = _finite(station)
            if station is not None:
                stations.add(station)
                if _finite(value) is not None:
                    available.add(station)
                    axis_points[axis].add(station)
        axis_points.setdefault(axis, set())

    coverage = []
    for (axis, label, _), (stations, available, trace_indices) in groups.items():
        within = [x for x in available if -tolerance <= x <= length + tolerance]
        first, last = (min(within), max(within)) if within else (None, None)
        coverage.append({'axis': axis, 'series': label, 'trace_indices': trace_indices, 'first_m': first, 'last_m': last,
            'left_end_available': first is not None and abs(first) <= tolerance,
            'right_end_available': last is not None and abs(last-length) <= tolerance,
            'missing_station_count': len(stations - available),
            'outside_span_count': sum(x < -tolerance or x > length+tolerance for x in available)})

    figure.layout.shapes = tuple(s for s in figure.layout.shapes if s.name != 'span-no-results')
    figure.layout.annotations = tuple(a for a in figure.layout.annotations if a.name != 'span-no-results')
    all_points = set().union(*axis_points.values())
    lower = min((x for x in all_points if x < -tolerance), default=0.)
    upper = max((x for x in all_points if x > length+tolerance), default=length)
    if strict_model_span:
        lower, upper = 0., length
    axes = {}
    for key in figure.layout:
        if not key.startswith('xaxis'):
            continue
        axis = 'x'+key[5:]
        values = axis_points.get(axis, set())
        axes[key] = [lower, upper]
        getattr(figure.layout, key).update(range=[lower, upper], autorange=False)
        if axis not in axis_points:
            continue
        bounded = [x for x in values if -tolerance <= x <= length+tolerance]
        gaps = [(0., min(bounded)), (max(bounded), length)] if bounded else [(0., length)]
        y_axis = next((t.yaxis or 'y' for t in figure.data if (t.xaxis or 'x') == axis), 'y')
        for left, right in gaps:
            if right-left <= tolerance:
                continue
            figure.add_shape(type='rect', name='span-no-results', xref=axis, yref=y_axis+' domain',
                x0=left, x1=right, y0=0, y1=1, fillcolor='#d6a35c', opacity=.18,
                line_width=0, layer='below')
            if right-left >= .16*length:
                figure.add_annotation(name='span-no-results', xref=axis, yref=y_axis+' domain',
                    x=(left+right)/2, y=.95, text='No results', showarrow=False,
                    font={'size':12, 'color':'#775927'})
    figure.update_layout(meta={**dict(figure.layout.meta or {}), 'span_coverage': {
        'model_span_m': [0., length], 'axis_ranges_m': axes, 'series': coverage,
        'strict_model_span': strict_model_span}})
    return figure


def coverage_note(figure):
    """Compact caption for incomplete coverage. Detailed records remain in chart metadata."""
    meta = figure.layout.meta or {}
    if meta.get('span_unrecorded'):
        return 'Model span unavailable; the axis follows stored stations.'
    cut = meta.get('cut_zero_plot133') or {}
    coverage = cut.get('display_span_coverage') or cut.get('original_span_coverage') or meta.get('span_coverage', {})
    groups = defaultdict(list)
    for row in coverage.get('series', []):
        if not (row['left_end_available'] and row['right_end_available']) or row['missing_station_count'] or row['outside_span_count']:
            key = (row['first_m'], row['last_m'], row['missing_station_count'], row['outside_span_count'],
                   row['left_end_available'] and row['right_end_available'])
            groups[key].append(row['series'])
    if not groups:
        return ''
    messages = []
    for (first, last, missing, outside, full_ends), labels in list(groups.items())[:3]:
        names = list(dict.fromkeys(labels))
        label = ', '.join(names[:3]) + (f' +{len(names)-3}' if len(names)>3 else '')
        notes = []
        if not full_ends:
            notes.append('no finite results' if first is None else
                         f'x={first:g} m only' if first == last else f'x={first:g}–{last:g} m')
        if missing:
            notes.append(f'{missing} unavailable station(s)')
        if outside:
            notes.append(f'{outside} station(s) outside model span' + (' (off-axis; retained in source audit)' if coverage.get('strict_model_span') else ''))
        messages.append(label+': '+', '.join(notes))
    if len(groups)>3:
        messages.append(f'{len(groups)-3} other coverage groups in figure audit')
    length = coverage['model_span_m'][1]
    shaded = any(s.name == 'span-no-results' for s in figure.layout.shapes)
    return f'Model span 0–{length:g} m. ' + '. '.join(messages) + '.' + (' Shaded zones lack results.' if shaded else '')


def uls_series(trace):
    name = str(trace.name or '')
    if name.startswith(('Demand ', 'Mux ', 'Vu ', 'Tu ', 'Vuy ', 'T ')):
        return 'Demand'
    if name in {'φMn', '±φVn', '±φTn'} or name.startswith(('φMn — ', '±φVn — ', '±φTn — ')):
        return 'Resistance'
    if name.startswith(('Max D/C', 'Investigation', 'Strength |Tu|/φTn', 'Original max check D/C')):
        return 'D/C'
    return None
