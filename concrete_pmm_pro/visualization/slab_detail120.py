"""Longitudinal bar schedule schematic on physical station axis, not bar counts."""
import plotly.graph_objects as go
from .slab_print72 import RESPONSE, GIRDER, MID_FILL, apply_print_layout
from .plot_readability import apply_global_plot_readability

def figure(detail):
    fig=go.Figure(); L=detail['length']
    for i,mat in enumerate(('Top longitudinal','Bottom longitudinal')):
        y=3-i*2
        fig.add_trace(go.Scatter(x=[0,L],y=[y,y],mode='lines',line=dict(color=GIRDER,width=4),name='Continuous original' if i==0 else 'Continuous original ',showlegend=i==0,hovertemplate=mat+' · original<extra></extra>'))
        for j,(a,b) in enumerate(detail['supplement_intervals'][i]):
            fig.add_trace(go.Scatter(x=[a,b],y=[y-.45,y-.45],mode='lines+markers',line=dict(color=RESPONSE,width=5),marker=dict(size=6),name='Supplemental bars',showlegend=i==0 and j==0 or i==1 and j==0 and not detail['supplement_intervals'][0],hovertemplate='%{x:.3f} m<extra>'+mat+'</extra>'))
        for a,b in detail['core_intervals'][i]:
            fig.add_shape(type='rect',x0=a,x1=b,y0=y-.72,y1=y+.24,fillcolor=MID_FILL,opacity=.22,line_width=0,layer='below')
            if len(detail['core_intervals'][i])<=3:
                fig.add_annotation(x=(a+b)/2,y=y+.32,text=f'Core {a:.2f}–{b:.2f} m',showarrow=False,font=dict(size=11,color=GIRDER))
        if len(detail['supplement_intervals'][i])<=3:
            for a,b in detail['supplement_intervals'][i]:
                fig.add_annotation(x=(a+b)/2,y=y-.81,text=f'Supplement {a:.2f}–{b:.2f} m',showarrow=False,font=dict(size=11,color=RESPONSE))
    fig.update_layout(title='Longitudinal detailing proposal — REVIEW',height=430,meta={'schematic':True,'full_deck_acceptance':False},legend=dict(orientation='h'))
    fig.update_xaxes(title='Station from model start (m)',range=[-.02*L,1.02*L]);fig.update_yaxes(tickvals=[1,3],ticktext=['Bottom longitudinal','Top longitudinal'],range=[-.10,3.65])
    fig=apply_global_plot_readability(apply_print_layout(fig))
    fig.update_layout(legend=dict(orientation="h",x=0,y=-.30),margin=dict(l=145,r=35,t=75,b=115))
    return fig
