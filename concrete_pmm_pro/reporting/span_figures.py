"""Longitudinal report chart scope. Section, plan and interaction axes stay native."""
from concrete_pmm_pro.visualization.span_coverage import show_span


_BEAM_WORKFLOWS = {'building_beam', 'bridge_beam', 'railway_u'}


def _beam_span(state):
    from .bg40_figures import span
    from .workflow_reports import workflow_key
    if workflow_key(state) == 'building_beam':
        from concrete_pmm_pro.ui.analysis_page import BUILDING_BEAM_GIRDER_SERVICE_LOAD_SETTINGS_KEY
        building = state.get(BUILDING_BEAM_GIRDER_SERVICE_LOAD_SETTINGS_KEY) or {}
        value = building.get('span_length_m') if hasattr(building, 'get') else getattr(building, 'span_length_m', None)
        if value:
            return value
    return span(state)


def _crossbeam_series(trace):
    name = str(trace.name or '')
    if name.startswith(('Demand ', 'Adopted φMn', '±φVn', '±φTn', 'Stress D/C',
                        'Transverse D/C', 'Longitudinal D/C', 'Tu/φTth activation',
                        'Top total stress', 'Bottom total stress', 'Absolute FEA displacement',
                        'Relative member')):
        return name
    return None


def prepare_span_figure(figure, state, spec):
    if figure is None:
        return None
    if spec.get('native_figure'):
        return figure  # Analysis owns axes, boundaries and all annotations.
    kind = spec['kind']
    plot = spec.get('plot')
    if kind == 'actions':
        return show_span(figure, _beam_span(state))
    if kind == 'workflow82' and plot in {'beam', 'utilization'} and (figure.layout.meta or {}).get('station_axis'):
        from .workflow_reports import workflow_key
        if plot == 'utilization' and workflow_key(state) not in _BEAM_WORKFLOWS:
            return figure
        length = _beam_span(state)
        if length is None:
            figure.update_layout(meta={**dict(figure.layout.meta or {}), 'span_unrecorded': True})
            return figure
        return show_span(figure, length, select=lambda t: t.name.rsplit(' | ', 1)[-1])
    if kind == 'workflow82' and plot == 'crossbeam':
        return show_span(figure, state.get('crossbeam_ui1_length_m'),
                         select=_crossbeam_series, merge_segments=True)
    if kind == 'slab_profile':
        return show_span(figure, figure.layout.xaxis.range[1],
                         select=lambda t: 'D/C' if t.name == 'Known max D/C' else None)
    return figure
