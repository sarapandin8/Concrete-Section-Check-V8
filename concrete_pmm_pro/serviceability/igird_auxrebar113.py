"""Read-only conditional AASHTO 9e temporary stress advisor.
Source: 2020 AASHTO LRFD 5.9.2.3.1a/b, Table 5.9.2.3.1b-1,
C5.9.2.3.1b and Fig. C5.9.2.3.1b-1 (Section 5, pp. 5-123–125).
Normal weight, nonsegmental precast I-girder, station-local gross elastic
uniaxial stress. No design approval; no change to production limits or model.
"""
import math
from shapely.geometry import Polygon, Point, box
from concrete_pmm_pro.core.models import Rebar, RebarMaterial
from concrete_pmm_pro.analysis.igird_modelsync109 import shared_flags, raw, FLEX
from .igird_stage111 import StationModel, enabled
from .igird_stageopt112 import STAGES

KSI=6.894757293168
K_AUX=.24*math.sqrt(KSI)
K_NO_AUX=.0948*math.sqrt(KSI)
CAP_NO_AUX=.2*KSI
FS_CAP=30*KSI
CLAUSE='AASHTO LRFD 9th (2020), 5.9.2.3.1a/b; Table 5.9.2.3.1b-1; C5.9.2.3.1b (pp. 5-123–125)'
NOTE=('Conditional code screening, not an approved change of stress limits. Normal-weight nonsegmental I-girder (lambda=1); verify project criteria, concrete strength at each stage, applicability of temporary-before-losses provisions (especially deck casting), bond/development and anchorage. No strand credit; ordinary bars only. No D-region, cracking, lifting stability, ULS or service approval. Native sampled stations only; no continuous-extrema guarantee.')


def positive(v):
    n=float(v)
    if not math.isfinite(n) or n<=0: raise ValueError('Positive finite material value required.')
    return n


def limits(fc):
    fc=positive(fc)
    return {'no_aux_mpa':min(K_NO_AUX*math.sqrt(fc),CAP_NO_AUX), 'bonded_mpa':K_AUX*math.sqrt(fc), 'compression_mpa':.65*fc}


def required_fc(tension, compression):
    t,c=float(tension),float(compression)
    if not all(math.isfinite(v) and v>=0 for v in (t,c)): raise ValueError('Invalid stress magnitude.')
    return max((t/K_AUX)**2,c/.65)


def polygon(geometry):
    p=Polygon([(v.x,v.y) for v in geometry.outer_polygon], [[(v.x,v.y) for v in h] for h in geometry.holes])
    if not p.is_valid or p.area<=0: raise ValueError('Invalid concrete polygon.')
    return p


def tensile_zone(p, top, bottom):
    """Integrate the full positive part of linear gross-section stress (N)."""
    t,b=float(top),float(bottom)
    if not all(math.isfinite(v) for v in (t,b)):raise ValueError('Invalid fiber stress.')
    xmin,ymin,xmax,ymax=p.bounds
    if ymax<=ymin:raise ValueError('Invalid section depth.')
    if max(t,b)<=0:return None,0.,'None'
    if min(t,b)>=0:zone=p;face='Full section' if min(t,b)>0 else ('Top' if t>b else 'Bottom')
    else:
        y0=ymin-b*(ymax-ymin)/(t-b)
        lo,hi=(y0,ymax) if t>0 else (ymin,y0)
        zone=p.intersection(box(xmin,lo,xmax,hi));face='Top' if t>0 else 'Bottom'
    if zone.area<=0:return None,0.,face
    stress=b+(t-b)*(zone.centroid.y-ymin)/(ymax-ymin)
    return zone,max(0.,zone.area*stress),face


def bars_from_state(state):
    if not state.get('section_has_ordinary_rebar',False) or state.get('rebars_valid_for_analysis') is not True:return []
    mats={m.name:m for m in (RebarMaterial.model_validate(v) for v in state.get('rebar_materials',[]))}
    bars=[];seen=set()
    for value in state.get('rebars',[]):
        b=Rebar.model_validate(value)
        key=(b.x_mm,b.y_mm)
        if key in seen:raise ValueError('Duplicate longitudinal bar center; review reinforcement.')
        seen.add(key)
        if b.material_name not in mats:raise ValueError('Missing ordinary bar material: '+b.material_name)
        fy=positive(mats[b.material_name].fy_MPa)
        bars.append((b,min(.5*fy,FS_CAP)))
    return bars


def development_credit(state,x,span):
    # Deliberately require a verified entered full-yield development length;
    # no inference from presence of steel or permissive legacy flags alone.
    flags=shared_flags(state);f=raw(state,FLEX)
    try:ld=float(f.get('bar_ld_mm',0))
    except (TypeError,ValueError):return False
    if not (flags['bars_continuous_confirmed'] and math.isfinite(ld) and ld>=304.8):return False
    return ((flags['left_bar_anchored'] or x*1000>=ld) and (flags['right_bar_anchored'] or (span-x)*1000>=ld))


def station(p,top,bottom,bars,developed):
    zone,force,face=tensile_zone(p,top,bottom)
    eligible=[]
    if zone is not None:
        for b,fs in bars:
            # Entire bar cross section must be in the tensile zone and concrete.
            if zone.covers(Point(b.x_mm,b.y_mm).buffer(b.diameter_mm/2)):
                eligible.append((b,fs))
    area=sum(b.area_mm2 for b,fs in eligible);nominal=sum(b.area_mm2*fs for b,fs in eligible)
    # Reference grade is least allowable stress of modeled grades. If no bars,
    # no area recommendation without a known material grade.
    ref_fs=min((fs for b,fs in bars),default=None)
    return {'face':face,'tension_force_kN':force/1000,'zone_area_mm2':zone.area if zone is not None else 0.,
            'area_required_mm2':force/ref_fs if ref_fs else None,'reference_fs_mpa':ref_fs,
            'area_available_mm2':area,'bar_count':len(eligible),
            'potential_resistance_kN':nominal/1000,'verified_resistance_kN':nominal/1000 if developed else 0.,
            'potential_deficit_kN':max(0.,force-nominal)/1000,
            'additional_area_mm2':max(0.,force-nominal)/ref_fs if ref_fs else None,
            'development_recorded':developed,'labels':', '.join(b.label or '?' for b,fs in eligible)}


def audit(state,result,strengths):
    if not enabled(state):raise ValueError('AASHTO 9th I-girder only.')
    span=positive(result['span_m']);m=StationModel(state,span);bars=bars_from_state(state)
    all_rows=[];summaries=[]
    for stage in STAGES:
        fc=positive(strengths[stage]);lim=limits(fc);rows=[]
        for case,c in result['stages'][stage]['cases'].items():
            for r in c['raw'].to_dict('records'):
                x=float(r['Station x (m)']);g,_=m.geometry_at(x);p=polygon(g)
                # Confirm native stress uses station-local gross geometry.
                if not math.isclose(float(r['SLS station basis A (mm2)']),p.area,rel_tol=1e-7,abs_tol=.01) or 'precast' not in str(r['Basis']).lower() or 'gross' not in str(r['Basis']).lower():
                    raise ValueError('Station stress basis is not local precast gross; conditional advisor blocked.')
                top,bottom=float(r['Top total (MPa)']),float(r['Bottom total (MPa)'])
                t,cmax=max(0.,top,bottom),max(0.,-top,-bottom)
                row=station(p,top,bottom,bars,development_credit(state,x,span))
                rows.append({'stage':stage,'case':case,'x_m':x,'top_mpa':top,'bottom_mpa':bottom,'tension_mpa':t,'compression_mpa':cmax,'conditional_dc':max(t/lim['bonded_mpa'],cmax/lim['compression_mpa']),'needs_higher_limit':t>lim['no_aux_mpa']+1e-9,**row})
        if not rows:raise ValueError('No temporary stage results.')
        gov=max(rows,key=lambda r:r['conditional_dc']);force=max(rows,key=lambda r:r['tension_force_kN']);high=[r for r in rows if r['needs_higher_limit']];deficit=max(high or rows,key=lambda r:r['potential_deficit_kN'])
        t=max(r['tension_mpa'] for r in rows);cmax=max(r['compression_mpa'] for r in rows)
        enough=all(r['potential_resistance_kN']+1e-8>=r['tension_force_kN'] for r in high)
        low_review=sum(0<r['tension_mpa']<=lim['no_aux_mpa']+1e-9 and r['verified_resistance_kN']+1e-8<r['tension_force_kN'] for r in rows)
        recorded=all(r['verified_resistance_kN']+1e-8>=r['tension_force_kN'] for r in rows)
        status='STRESS EXCEEDS CONDITIONAL LIMIT' if gov['conditional_dc']>1 else 'MORE STEEL REQUIRED FOR HIGHER LIMIT' if not enough else 'DEVELOPMENT REVIEW' if not recorded else 'CONDITIONAL REVIEW'
        summaries.append({'stage':stage,'fc_mpa':fc,**lim,'current_dc':result['stages'][stage]['summary']['Utilization'],'conditional_dc':gov['conditional_dc'],'stress_x_m':gov['x_m'],'max_tension_mpa':t,'minimum_fc_fixed_stress_mpa':required_fc(t,cmax),'max_tension_force_kN':force['tension_force_kN'],'force_x_m':force['x_m'],'area_required_at_force_max_mm2':force['area_required_mm2'],'area_available_at_force_max_mm2':force['area_available_mm2'],'max_additional_area_mm2':deficit['additional_area_mm2'] if high else 0.,'deficit_x_m':deficit['x_m'],'higher_limit_stations':len(high),'low_tension_zone_classification_review':low_review,'potential_steel_sufficient':enough,'recorded_development_sufficient':recorded,'status':status,'stations':len(rows)})
        all_rows.extend(rows)
    return {'summaries':summaries,'rows':all_rows,'clause':CLAUSE,'note':NOTE}


def conditional_scenarios(study):
    """Rank existing fixed-Pe study by release/lift strength requirement, not approval."""
    rows=[]
    for c in study['candidates']:
        if c['kind'] not in ('baseline','lifting','debond'):continue
        req={s:required_fc(c['checks'][s]['tension_mpa'],c['checks'][s]['compression_mpa']) for s in STAGES}
        rows.append({'Scenario':c['label'],'Minimum release / lift fc (MPa)':max(req[STAGES[0]],req[STAGES[1]]),'Minimum construction fc (MPa)':req[STAGES[2]],'Status':'REVIEW — auxiliary steel / losses / detailing not checked for scenario'})
    return sorted(rows,key=lambda r:r['Minimum release / lift fc (MPa)'])
