"""Read-only figures for the shared workflow calculation reports."""
from __future__ import annotations
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from .bg40_figures import COLORS,finish,section
from .curve_identity import curve_groups, finite_numeric, station_mode

RATIOS=('dcr','utilization','D/C value','Utilization value','Utilization','Overall D/C value',
    'Governing D/C value','Stress D/C value','Transverse D/C value','Longitudinal D/C value','D/C')
DEMAND_CAPACITY={
    'Flexure':(('Demand kN-m','Mux'),('Capacity kN-m','φMn kN-m'),'|Moment| (kN·m)'),
    'Shear':(('Abs demand kN','Demand kN','Vuy'),('φVn kN','phiVn kN'),'|Shear| (kN)'),
    'Torsion':(('Abs demand kN-m','Demand kN-m','Tu'),('phiTn kN-m','φTn kN-m'),'|Torque| (kN·m)')}


def number_column(data,choices):
    return next((k for k in choices if k in data and finite_numeric(data[k]).notna().any()),None)


def plottable(data): return number_column(data,RATIOS) is not None


def beam_plottable(data):
    return plottable(data) or number_column(data,('Demand kN-m','Abs demand kN','Demand kN','Abs demand kN-m')) is not None


def utilization(data,title, *, beam_stations=False):
    ratios=[c for c in RATIOS if c in data and finite_numeric(data[c]).notna().any()]
    components=[c for c in ratios if c in ('Overall D/C value','Governing D/C value','Stress D/C value','Transverse D/C value','Longitudinal D/C value')]
    ratios=list(dict.fromkeys([*ratios[:1], *components]))
    if not ratios: return None
    xkey=next((k for k in ('Station s (m)','Station x (m)','x (m)','Station (m)') if k in data),None)
    if xkey is None and beam_stations and 'Governing x' in data:
        xkey='Governing x'
    if xkey:
        x=finite_numeric(data[xkey].astype(str).str.replace(' m','',regex=False))
        data=data.assign(_station_m=x)
    figure=go.Figure()
    groups=curve_groups(data) if xkey else [('',data)]
    ambiguous_groups=[]; missing_coordinates=0
    for gi,(suffix,rows) in enumerate(groups):
        if xkey:
            rows=rows.sort_values('_station_m',kind='stable')
            mode, ambiguous, missing=station_mode(rows,'_station_m',force_markers='Section face' in data)
            if ambiguous: ambiguous_groups.append(suffix or 'Stored rows')
            missing_coordinates+=missing
        for ri,ratio in enumerate(ratios):
            if xkey:
                x=rows['_station_m']
            else:
                labels=[k for k in ('combo_name','Stage','Case','Case Name','Check','point_name') if k in rows]
                x=rows[labels].astype(str).agg(' | '.join,axis=1) if labels else [f'Row {i+1}' for i in range(len(rows))]
                mode='markers'
            figure.add_trace(go.Scatter(x=x,y=finite_numeric(rows[ratio]),mode=mode,
                name=(suffix+' | ' if suffix else '')+ratio,connectgaps=False,
                line={'color':COLORS[(gi+ri)%len(COLORS)],'width':2.5},marker={'size':8}))
    figure.add_hline(y=1.,line_dash='dash',line_color='#c62828',annotation_text='Check limit = 1.0',annotation_position='top right')
    figure.update_xaxes(title='Station x (m)' if beam_stations and xkey else xkey or 'Stored case / check point')
    figure.update_yaxes(title='Utilization D/C',rangemode='tozero')
    figure.update_layout(meta={'combined_vector_created':False,'station_axis':bool(xkey),'source_cases':{f'C{i+1}':label for i,(label,_) in enumerate(groups) if label},'ambiguous_station_groups':ambiguous_groups,'missing_coordinate_count':missing_coordinates})
    return finish(figure,title)


def beam(data,spec):
    check=spec['plot_check']
    if check not in DEMAND_CAPACITY: return utilization(data,spec['title'],beam_stations=True)
    demands,capacities,unit=DEMAND_CAPACITY[check]
    demand,capacity=number_column(data,demands),number_column(data,capacities)
    if not demand: return utilization(data,spec['title'],beam_stations=True)
    xkey=next((k for k in ('Station x (m)','Station s (m)','Governing x') if k in data),None)
    if not xkey: return utilization(data,spec['title'],beam_stations=True)
    data=data.copy(); data['_x']=finite_numeric(data[xkey].astype(str).str.replace(' m','',regex=False))
    groups=curve_groups(data)
    ambiguous_groups=[]; missing_coordinates=0
    has_ratio=plottable(data)
    figure=make_subplots(rows=2 if has_ratio else 1,cols=1,shared_xaxes=True,vertical_spacing=.18 if has_ratio else 0.)
    for i,(case,rows) in enumerate(groups):
        rows=rows.sort_values('_x',kind='stable'); prefix=str(case)+' | ' if case else ''
        mode, ambiguous, missing=station_mode(rows,'_x')
        if ambiguous: ambiguous_groups.append(case or 'Stored rows')
        missing_coordinates+=missing
        for col,label,dash in ((demand,'|Demand|','solid'),(capacity,'|Resistance|','dash')):
            if col:
                figure.add_trace(go.Scatter(x=rows['_x'],y=finite_numeric(rows[col]).abs(),
                    name=prefix+label,mode=mode,connectgaps=False,
                    line={'color':COLORS[i%len(COLORS)],'dash':dash,'width':2.5},marker={'size':6}),row=1,col=1)
        if has_ratio:
            ratios=[c for c in RATIOS if c in rows and finite_numeric(rows[c]).notna().any()]
            selected=list(dict.fromkeys([*ratios[:1], *(c for c in ratios if c in ('Overall D/C value','Governing D/C value','Stress D/C value','Transverse D/C value','Longitudinal D/C value'))]))
            for j,ratio in enumerate(selected):
                figure.add_trace(go.Scatter(x=rows['_x'],y=finite_numeric(rows[ratio]),
                    name=prefix+ratio,mode=mode,connectgaps=False,
                    line={'color':COLORS[i%len(COLORS)],'width':2.5,'dash':('solid','dash','dot','dashdot','longdash','longdashdot')[j%6]},
                    marker={'size':6,'symbol':('circle','square','diamond','cross','triangle-up','triangle-down')[j%6]}),row=2,col=1)
    figure.update_yaxes(title=unit,row=1,col=1)
    if has_ratio:
        figure.add_hline(y=1.,line_dash='dash',line_color='#c62828',row=2,col=1)
        figure.update_yaxes(title='Utilization D/C',rangemode='tozero',row=2,col=1)
    figure.update_xaxes(title='Station x (m)',row=2 if has_ratio else 1,col=1)
    figure.update_layout(meta={'combined_vector_created':False,'station_axis':bool(xkey),'source_cases':{f'C{i+1}':str(c) for i,(c,_) in enumerate(groups) if c},'ambiguous_station_groups':ambiguous_groups,'missing_coordinate_count':missing_coordinates})
    return finish(figure,spec['title'],height=850)


def stress_points(data,title):
    stress=number_column(data,('total_stress_MPa','stress_MPa','Stress MPa','Actual stress (MPa)'))
    if not stress: return utilization(data,title)
    figure=go.Figure(); groups=curve_groups(data,exclude=('point_name','fiber','section face'))
    point=next((k for k in ('point_name','Fiber','Point','Station s (m)') if k in data),None)
    for i,(case,rows) in enumerate(groups):
        x=rows[point].astype(str) if point else [str(n+1) for n in range(len(rows))]
        figure.add_trace(go.Scatter(x=x,y=finite_numeric(rows[stress]),mode='markers',
            name=str(case)+' | stress',marker={'size':10,'color':COLORS[i%len(COLORS)]}))
        limit=number_column(rows,('limit_MPa','Limit stress (MPa)'))
        if limit:
            values=finite_numeric(rows[limit])
            if limit=='limit_MPa' and 'stress_type' in rows: values=values.where(~rows['stress_type'].astype(str).str.lower().eq('compression'),-values.abs())
            figure.add_trace(go.Scatter(x=x,y=values,mode='markers',name=str(case)+' | applicable signed limit',
                marker={'size':11,'color':'#c62828','symbol':'line-ew','line':{'width':2}}))
    figure.add_hline(y=0.,line_color='#64748b',line_width=1)
    figure.update_xaxes(title=point or 'Stored check point'); figure.update_yaxes(title='Signed concrete stress (MPa)')
    figure.update_layout(meta={'source_cases':{f'C{i+1}':label for i,(label,_) in enumerate(groups) if label},'combined_vector_created':False})
    return finish(figure,title)


def pmm(state,spec):
    result=state.get('rc_pmm_result') or state.get('pmm_result')
    if result is None: return None
    from concrete_pmm_pro.analysis.result_models import pmm_result_to_display_dataframe
    data=pmm_result_to_display_dataframe(result)
    if data.empty: return None
    z=data['phiPn_capped_N'].fillna(data['phiPn_N']) if 'phiPn_capped_N' in data else data['phiPn_N']
    fig=go.Figure(go.Scatter3d(x=data['phiMnx_Nmm']/1e6,y=data['phiMny_Nmm']/1e6,z=z/1e3,
        mode='markers',name='Stored factored PMM points',marker={'size':3.5,'color':COLORS[0],'opacity':.65}))
    dc=state.get('rc_demand_capacity_result') or state.get('demand_capacity_summary')
    if dc is not None:
        rows=getattr(dc,'results',[])
        fig.add_trace(go.Scatter3d(x=[r.Mux_Nmm/1e6 for r in rows],y=[r.Muy_Nmm/1e6 for r in rows],z=[r.Pu_N/1e3 for r in rows],
            mode='markers+text',text=[r.combo_name for r in rows],name='ULS demand points',marker={'size':6,'color':'#c62828'}))
    axes={k:{'title':{'text':title,'font':{'size':22}},'tickfont':{'size':20}} for k,title in
        (('xaxis','φMnx / Mux (kN·m)'),('yaxis','φMny / Muy (kN·m)'),('zaxis','φPn / Pu (kN)'))}
    fig.update_layout(scene={**axes,'aspectmode':'cube','camera':{'eye':{'x':1.35,'y':1.35,'z':.85},'projection':{'type':'orthographic'}}})
    return finish(fig,spec['title'],height=800)


def crossbeam(state,spec):
    """Use the Analysis figure arguments and static layout, not report-only curves."""
    from collections.abc import Mapping
    from concrete_pmm_pro.ui import analysis_page as ap
    from concrete_pmm_pro.crossbeam.construction_stage import normalize_construction_method
    from concrete_pmm_pro.analysis.crossbeam_uls import build_crossbeam_uls_flexure_preparation
    from concrete_pmm_pro.analysis.crossbeam_uls_torsion import build_crossbeam_uls_torsion_preparation
    from concrete_pmm_pro.analysis.crossbeam_uls_combined_vt import build_crossbeam_uls_combined_vt_preparation
    from concrete_pmm_pro.analysis.crossbeam_sls_transfer import build_crossbeam_transfer_stress_preparation, build_crossbeam_service_stress_preparation
    from concrete_pmm_pro.analysis.crossbeam_sls_deflection import build_crossbeam_deflection_preparation, build_crossbeam_deflection_stage_preparation
    result = state.get(spec['source_key']) or {}
    check = spec['plot_check']; case = spec.get('case')
    rows = pd.DataFrame(result.get('rows') or [])
    fibers = pd.DataFrame(result.get('fiber_rows') or [])
    segments = state.get('crossbeam_ui1_segment_layout_rows') or []
    end = result.get('pt_end_zone_settings')
    common = dict(segment_rows=segments, pt_end_zone_settings=end if isinstance(end, Mapping) else None,
        construction_method=normalize_construction_method(state.get('crossbeam_ptloss3b1_construction_method')),
        member_length_m=ap._beam_uls_float(result.get('member_length_m')))
    def current(prep):
        return prep.ready and prep.fingerprint == (result.get('input_fingerprint') or result.get('fingerprint'))
    if check == 'Flexure':
        prep = build_crossbeam_uls_flexure_preparation(state)
        if not current(prep): return None
        fig = ap._make_crossbeam_uls_flexure_figure(ap._crossbeam_uls_demand_dataframe(prep), rows,
            support_footprints=list(result.get('support_footprints') or []), **common)
    elif check == 'Shear':
        from concrete_pmm_pro.analysis.crossbeam_uls_shear import build_crossbeam_uls_shear_preparation
        if not current(build_crossbeam_uls_shear_preparation(state)): return None
        locations = rows.get('Location type', pd.Series('', index=rows.index)).astype(str)
        guard = rows.loc[locations.eq('PHYSICAL SEGMENT JOINT')].copy()
        support = rows.loc[locations.isin(['COLUMN FACE', 'ACI h/2 CRITICAL SECTION'])].copy()
        fig = ap._make_crossbeam_uls_shear_figure(ap._crossbeam_shear_demand_plot_rows(rows), rows.copy(), guard,
            support, support_footprints=list(result.get('support_footprints') or []), **common)
    elif check in ('Torsion', 'Shear + Torsion'):
        prep = (build_crossbeam_uls_torsion_preparation if check == 'Torsion' else build_crossbeam_uls_combined_vt_preparation)(state)
        if not current(prep): return None
        if check == 'Torsion':
            fig = ap._make_crossbeam_uls_torsion_figure(rows, list(prep.support_footprints), **common)
        else:
            fig = ap._make_crossbeam_uls_combined_vt_component_figure(rows, list(prep.support_footprints),
                component=spec['component'], **common)
    elif check in ('At Transfer', 'At Final Service'):
        final = check == 'At Final Service'
        prep = (build_crossbeam_service_stress_preparation if final else build_crossbeam_transfer_stress_preparation)(state)
        if not current(prep) or rows.empty or not rows['Case'].astype(str).eq(str(case)).any(): return None
        options = dict(stage_title='Concrete Stress At Final Service', joint_transfer_no_tension=False,
            compression_column="0.60f'c reference MPa", compression_trace_name="0.60f'c compression reference",
            tension_column='Class U threshold MPa', tension_trace_name='Class U threshold',
            upper_class_threshold_column='Class C threshold MPa', upper_class_threshold_trace_name='Class C threshold',
            code_subtitle="ACI 318-19 24.5.2 · Class U ≤0.62√f'c · Class T ≤1.00√f'c · Class C >1.00√f'c · "
            "0.60f'c shown continuously as reference; active acceptance applies Class U/T only · "
            "stress compression negative / tension positive") if final else {}
        fig = ap._make_crossbeam_transfer_stress_figure(rows, fibers, case_name=str(case),
            member_length_m=float(prep.member_length_m), column_rows=list(prep.column_rows), **options)
    elif 'deflection' in check.lower():
        stage = spec.get('stage')
        prep = build_crossbeam_deflection_preparation(state) if check == 'Deflection' else build_crossbeam_deflection_stage_preparation(state, stage)
        if not current(prep): return None
        fig = ap._make_crossbeam_sls_deflection_figure(result, stage=stage, case_name=str(case),
            member_length_m=float(prep.member_length_m), column_rows=list(prep.column_rows))
    else:
        return None
    if fig is None or not fig.data: return None
    return ap._prepare_beam_uls_static_figure(fig)


def crossbeam_system(state,spec):
    # The UI elevation helper canonicalizes global session inputs. Keep report
    # drawing pure, preserving the supplied segment and column references.
    fig=go.Figure()
    for i,row in enumerate(state.get('crossbeam_ui1_segment_layout_rows') or []):
        start,end=float(row.get('x_start_m',row.get('s_start (m)',0.))),float(row.get('x_end_m',row.get('s_end (m)',0.)))
        fig.add_trace(go.Scatter(x=[start,end],y=[0.,0.],mode='lines',line={'width':24,'color':COLORS[i%len(COLORS)]},
            name=str(row.get('Segment') or i+1)+' | '+str(row.get('Section ID') or 'Source section')))
        fig.add_annotation(x=(start+end)/2,y=.15,text=str(row.get('Segment') or i+1),showarrow=False)
    for row in state.get('crossbeam_ptloss3b1_column_rows') or []:
        x=float(row.get('Station s (m)',0.))
        fig.add_trace(go.Scatter(x=[x,x],y=[-.55,-.06],mode='lines',line={'width':10,'color':'#64748b'},name=str(row.get('Column ID') or 'Column reference')))
    length=float(state.get('crossbeam_ui1_length_m') or 0.)
    fig.update_xaxes(title='Member station s (m)',range=[-length*.04,length*1.04]); fig.update_yaxes(visible=False,range=[-.75,.35])
    fig.update_layout(meta={'source':'Stored section layout and column references','restraints_inferred':False})
    return finish(fig,spec['title'])


def build(state,spec):
    kind=spec['plot']
    if kind=='native_loss_component':
        from .crossbeam_loss104 import render
        return render(state,spec)
    if kind in {'native_tendon_plan','native_tendon_elevation'}:
        from .crossbeam_tendon103 import render
        return render(state,spec)
    if kind in {'native_sls_section','native_sls_bar'}:
        from .native_figures99 import section_stress
        return section_stress(state,spec)
    if kind=='native_pmm':
        from .native_figures99 import pmm as native_pmm
        return native_pmm(state,spec)
    if kind=='native_beam':
        from .native_figures99 import beam as native_beam
        return native_beam(state,spec)
    if kind=='section': return section(state)
    if kind=='system':
        from .bg40_figures import system
        return system(state)
    if kind=='crossbeam_system': return crossbeam_system(state,spec)
    if kind=='crossbeam_section':
        from concrete_pmm_pro.crossbeam.section_library import build_geometry_for_definition
        from concrete_pmm_pro.visualization.section_plot import create_section_preview
        return finish(create_section_preview(build_geometry_for_definition(spec['definition'])),spec['title'])
    if kind=='pmm': return pmm(state,spec)
    if kind=='crossbeam': return crossbeam(state,spec)
    if kind=='deflection82':
        from concrete_pmm_pro.serviceability.girder_deflect70 import current
        from concrete_pmm_pro.visualization.girder_deflect70 import figure
        result=current(state)
        if result is None: return None
        fig=figure(result,spec['stage'],spec.get('girder')); fig.update_layout(title={'text':spec['title']}); return fig
    data=pd.DataFrame(spec.get('data') or [])
    if kind=='stress_points': return stress_points(data,spec['title'])
    if kind=='beam': return beam(data,spec)
    return utilization(data,spec['title'])
