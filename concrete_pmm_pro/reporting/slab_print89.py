"""Fit slab plans to the Word print width at the source coordinate scale."""
import math


def _label(name):
    names = {'Review / missing': 'Review/missing', 'Excluded end zones': 'Excluded ends',
             'I-girder CL': 'Girder CL', 'Diaphragm CL': 'Diaphragm',
             'Contact / omitted scope': 'Omitted scope', 'Support faces': 'Support face',
             'Known max D/C': 'Max D/C'}
    for prefix in ('Gov. D/C ', 'Gov. local '):
        if name.startswith(prefix):
            return 'Gov. ' + name[len(prefix):]
    return names.get(name, name)


def fit_slab_figure(figure, kind):
    plan = kind in {'slab_plan', 'punching', 'punching_perimeters'}
    width, left, top = 1200, 100, 85
    right, bottom = (100, 145) if plan else (45, 115)
    plot_width = width-left-right
    plot_height = 540 if plan else 245
    x_range, y_range = figure.layout.xaxis.range, figure.layout.yaxis.range
    if plan and x_range and y_range:
        try:
            dx = abs(float(x_range[1])-float(x_range[0]))
            dy = abs(float(y_range[1])-float(y_range[0]))
        except (ValueError, TypeError):
            dx = dy = 0
        if dx > 0 and dy > 0 and math.isfinite(dx) and math.isfinite(dy):
            plot_height = max(220, math.ceil(min(1200, plot_width*dy/dx)))
    for annotation in figure.layout.annotations:
        name = str(annotation.name or '')
        if name.startswith('slab-girder-') and name != 'slab-girder-key':
            annotation.text = name.removeprefix('slab-girder-')
            annotation.update(xref='paper', x=.99, xanchor='right', xshift=-4,
                              font={'size':22}, borderpad=1)
        elif name.startswith('slab-bearing-'):
            annotation.font.size = 19
    for trace in figure.data:
        if trace.name:
            trace.name = _label(trace.name)
        marker = getattr(trace, 'marker', None)
        if plan and marker is not None and getattr(marker, 'showscale', False):
            marker.colorbar.update(x=1.012, xanchor='left', thickness=14, len=.76,
                                   tickfont={'size':22}, title={'font':{'size':23}})
    figure.update_layout(width=width, height=top+plot_height+bottom,
        font={'size':23}, title={'font':{'size':26}, 'x':.5, 'xanchor':'center'},
        margin={'l':left,'r':right,'t':top,'b':bottom,'pad':0},
        legend={'font':{'size':20}, 'orientation':'h', 'bgcolor':'rgba(0,0,0,0)',
            'borderwidth':0, 'x':0, 'xanchor':'left', 'xref':'paper',
            'y':-75/plot_height, 'yanchor':'top', 'yref':'paper',
            'entrywidth':190, 'entrywidthmode':'pixels'})
    for axis in (figure.update_xaxes, figure.update_yaxes):
        axis(domain=[0,1], tickfont_size=23, title_font_size=24, title_standoff=10, automargin=False)
    return figure
