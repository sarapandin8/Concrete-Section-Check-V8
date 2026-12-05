"""Four mat governing source ratios; no interpolation or unknown as zero."""
import math
import plotly.graph_objects as go
from .slab_print72 import RESPONSE, LIMIT_FILL, GIRDER, apply_print_layout
from .plot_readability import apply_global_plot_readability


def figure(result):
    rows=result['rows']; g=rows.loc[rows.groupby('Mat',sort=False)['D/C'].idxmax()]
    values=[float(d) if math.isfinite(d) else None for d in g['D/C']]
    fig=go.Figure(go.Bar(x=g['Mat'],y=values,
        marker_color=[LIMIT_FILL if d>1 else RESPONSE for d in g['D/C']],
        customdata=g[['OutputCase','AreaElem','Joint']],
        hovertemplate='%{x}<br>D/C %{y:.3f}<br>%{customdata[0]} · %{customdata[1]} / %{customdata[2]}<extra></extra>'))
    fig.add_hline(y=1,line_dash='dash',line_color=GIRDER)
    fig.update_layout(title='Service crack control · governing native D/C — REVIEW',height=370,
        yaxis_title='Known D/C',meta={'full_deck_acceptance':False,'source_values':True})
    return apply_global_plot_readability(apply_print_layout(fig))
