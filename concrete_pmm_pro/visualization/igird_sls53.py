"""One chart grammar for staged I-girder SLS; stored stresses only."""
import math
from html import escape
import textwrap
import pandas as pd
import plotly.graph_objects as go

from .span_coverage import show_span, coverage_note

COLORS = {'top': '#1565c0', 'bottom': '#008577', 'compression': '#c62828',
          'tension': '#c2185b', 'governing': '#263238'}


def apply_sls_layout(fig):
    """Keep the same legend footprint after the app's global readability pass."""
    fig.update_layout(legend={'itemwidth': 35, 'entrywidth': 112,
        'entrywidthmode': 'pixels', 'font': {'size': 12},
        'x': .5, 'xanchor': 'center', 'y': -.22, 'yanchor': 'top'})
    return fig


def stress_figure(case_result, *, stage, component, span_m, context_label=''):
    split = case_result['split']
    data = case_result['raw']
    raw = data
    fig = go.Figure()
    fibers = []
    if not split.empty:
        data = split.loc[split['Concrete component'] == component]
        for fiber in data['Fiber'].drop_duplicates():
            points = data.loc[data['Fiber'] == fiber].sort_values(['Station x (m)'] + (['CSI source row'] if 'CSI source row' in data else []), kind='stable')
            fibers.append(('Top' if str(fiber).startswith('Top') else 'Bottom',
                           points['Station x (m)'].tolist(), points['Total stress (MPa)'].tolist()))
    else:
        for name, col in [('Top', 'Top total (MPa)'), ('Bottom', 'Bottom total (MPa)')]:
            points = data.sort_values('Station x (m)', kind='stable')
            fibers.append((name, points['Station x (m)'].tolist(), points[col].tolist()))
    # Every raw row represents one expected point per material fiber. In
    # native CSI data the Excel row is unique within a review case. Join only
    # on that identity (never x alone: Before and After may share x).
    if not split.empty and 'CSI source row' in raw and raw['CSI source row'].notna().all() and raw['CSI source row'].is_unique:
        expected = raw.sort_values(['Station x (m)', 'CSI source row'], kind='stable')
        aligned = []
        for name in ('Top', 'Bottom'):
            points = data.loc[data['Fiber'].astype(str).str.startswith(name)]
            if 'CSI source row' in points and points['CSI source row'].is_unique:
                keyed = points.set_index('CSI source row')
                values = []
                for _, row in expected.iterrows():
                    key = row['CSI source row']
                    value = float('nan')
                    if key in keyed.index and float(keyed.loc[key, 'Station x (m)']) == float(row['Station x (m)']):
                        value = keyed.loc[key, 'Total stress (MPa)']
                    values.append(value)
                aligned.append((name, expected['Station x (m)'].tolist(), values))
            else:
                # Ambiguous identities are not safe to map onto native rows.
                aligned.append((name, expected['Station x (m)'].tolist(), [float('nan')]*len(expected)))
        fibers = aligned
    for name, x, y in sorted(fibers):
        fig.add_trace(go.Scatter(x=x, y=y, name=name+' fiber', mode='lines+markers',
            line={'color': COLORS[name.lower()], 'width': 2.6, 'dash': 'solid' if name == 'Top' else 'dash'},
            marker={'size': 4, 'symbol': 'circle' if name == 'Top' else 'square'}, cliponaxis=False,
            connectgaps=False, hovertemplate=name+' · %{y:.3f} MPa<extra></extra>'))
    limits = case_result['limits'][component]
    fig.add_trace(go.Scatter(x=[0, span_m], y=[-limits['compression']]*2,
        name='Compression limit', mode='lines', line={'color': COLORS['compression'], 'dash': 'dash', 'width': 1.7},
        hovertemplate='Compression limit · %{y:.3f} MPa<extra></extra>'))
    fig.add_trace(go.Scatter(x=limits['x'], y=limits['tension'], name='Tension limit', mode='lines',
        line={'color': COLORS['tension'], 'dash': 'dot', 'width': 1.9},
        connectgaps=False, hovertemplate='Tension limit · %{y:.3f} MPa<extra></extra>'))
    checks = [r for r in case_result['checks'] if r.get('Concrete component', 'Precast beam') == component]
    # Hover carries the detail. Text placed on curves collided with limits and
    # endpoint stresses in the old graph, especially on narrow screens.
    for row in checks:
        x, y = row.get('Station x (m)'), row.get('Actual stress (MPa)')
        if x is not None and y is not None and math.isfinite(float(y)):
            fig.add_trace(go.Scatter(x=[x], y=[y], name=str(row.get('Controls', row.get('Demand'))),
                mode='markers', marker={'size': 10, 'symbol': 'diamond-open', 'color': COLORS['governing'], 'line': {'width': 2}},
                showlegend=False, cliponaxis=False, hovertemplate='Controlling '+str(row.get('Controls', row.get('Demand')))+
                ' · x=%{x:.3f} m<br>%{y:.3f} MPa<extra></extra>'))
    title_component = 'Slab' if component == 'CIP / topping' else 'Precast beam'
    context_lines = textwrap.wrap(context_label, width=82, break_long_words=True) if context_label else []
    title = escape(stage.replace(' stage', '')+' · '+title_component)
    if context_lines:
        title += '<br><sup>'+'<br>'.join(escape(s) for s in context_lines)+'</sup>'
    extra = 16 * max(0, len(context_lines)-1)
    fig.update_layout(template='plotly_white', height=470+extra, meta={'igird_sls_version': 'IGIRDER.SLS53'},
        title={'text': title,
               'font': {'size': 19}, 'x': .5, 'xanchor': 'center', 'y': .92, 'yanchor': 'top'},
        margin={'l': 66, 'r': 26, 't': 66+extra, 'b': 100},
        font={'family': 'Arial, sans-serif', 'size': 13, 'color': '#334155'},
        hovermode='x unified', hoverlabel={'font_size': 12},
        legend={'orientation': 'h', 'x': .5, 'xanchor': 'center', 'y': -.22,
                'yanchor': 'top', 'entrywidth': 156, 'font': {'size': 12}},
        xaxis={'title': {'text': 'Distance x (m)', 'standoff': 12}, 'range': [0, float(span_m)],
               'fixedrange': False, 'showline': True, 'linecolor': '#cbd5e1', 'automargin': True},
        yaxis={'title': {'text': 'Stress (MPa)', 'standoff': 10}, 'showline': True,
               'linecolor': '#cbd5e1', 'gridcolor': '#e8edf3', 'zeroline': True,
               'zerolinecolor': '#64748b', 'zerolinewidth': 1.2, 'automargin': True})
    if stage == 'Lifting stage':
        for x in case_result.get('lifting_points_m', []):
            if 0 < x < span_m:
                fig.add_vline(x=x, line_width=1, line_dash='dot', line_color='#64748b')
    apply_sls_layout(fig)
    fig = show_span(fig, span_m, select=lambda t: t.name if t.name in {'Top fiber', 'Bottom fiber'} else None, strict_model_span=True)
    def finite(value):
        try:
            return math.isfinite(float(value))
        except (ValueError, TypeError):
            return False
    counts = {t.name: sum(finite(x) and finite(y) for x,y in zip(t.x,t.y))
              for t in fig.data if t.name in {'Top fiber','Bottom fiber'}}
    fig.update_layout(meta={**dict(fig.layout.meta or {}), 'sls_plot_rows': {
        'expected_per_fiber': len(raw), 'finite_top': counts.get('Top fiber',0),
        'finite_bottom': counts.get('Bottom fiber',0),
        'station_coordinates': int(raw['Station x (m)'].nunique())}})
    return fig


def stress_coverage_message(fig):
    audit = (fig.layout.meta or {}).get('sls_plot_rows', {})
    if not audit:
        return '', ''
    expected = audit['expected_per_fiber']
    summary = (f"Selected case: {expected} result rows · {audit['station_coordinates']} distinct station coordinates · "
               f"Top {audit['finite_top']}/{expected} · Bottom {audit['finite_bottom']}/{expected} finite points.")
    warning = coverage_note(fig)
    if expected == 0 or any(audit[k] != expected for k in ('finite_top','finite_bottom')):
        warning = ('Incomplete stress curves; no missing stress is inferred. ' + warning).strip()
    return summary, warning
