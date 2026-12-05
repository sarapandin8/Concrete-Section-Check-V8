"""Bounded coupled temporary-stage screening, not a design optimizer/approval.
No mutations, no loss or ULS solver calls. Reuses 111–113 kernels.
"""
from dataclasses import replace
from functools import lru_cache
import math
from . import igird_stageopt112 as opt, igird_auxrebar113 as aux
from .igird_stage111 import StationModel
from .girder_prestress import girder_prestress_stress_at_y

NOTE = ('Bounded joint lifting-position / existing-sleeve screen. Applied stage Pe and '
        'external actions are fixed; strength targets change limits only. Conditional AASHTO 9th '
        'temporary limits require project applicability, actual stage strength and bonded auxiliary '
        'steel development. Final service uses the native staged preview with only the local Pe '
        'stress replaced, at existing source stations. Losses, ULS, D-regions, deck history, '
        'deflection, lifting stability/inserts and debonding code limits remain unverified. '
        'No scenario is approved or applied.')


def stress_ratio(value, comp, tens):
    if not all(math.isfinite(v) for v in (value,comp,tens)) or min(comp,tens)<0:
        raise ValueError('Invalid service stress or limit.')
    limit=tens if value>=0 else comp
    return abs(value)/limit if limit else (math.inf if abs(value)>1e-9 else 0.)


def service_screen(result, base, variant):
    """Exact replacement within native elastic split assumptions, not new history.
    Fail closed on missing split, embedded prestress, or baseline parity failure.
    """
    worst=0.; control=None; n=0
    for name,case in result['stages']['Service stage']['cases'].items():
        raw,split=case['raw'],case['split']
        if raw.empty or split.empty or len(split)!=4*len(raw):
            raise ValueError('Final service split is incomplete.')
        if float(raw['Station x (m)'].min())>1e-7 or float(raw['Station x (m)'].max())<base.span-1e-7:
            raise ValueError('Final service source does not cover both physical ends.')
        if not raw['SLS force content'].eq('total_external').all():
            raise ValueError('Joint advisor requires imported total external service loads excluding prestress.')
        # Require exactly the four native fibers for every source occurrence.
        if raw['CSI source row'].duplicated().any() or raw['CSI source row'].isna().any():
            raise ValueError('Final service source identity is ambiguous.')
        expected={('Precast beam','Bottom of beam'),('Precast beam','Top of beam'),('CIP / topping','Bottom of CIP/topping'),('CIP / topping','Top of CIP/topping')}
        groups=split.groupby('CSI source row',dropna=False)
        if set(groups.groups)!=set(raw['CSI source row']) or any(len(g)!=4 or set(zip(g['Concrete component'],g['Fiber']))!=expected for _,g in groups):
            raise ValueError('Final service source-fiber identities are incomplete or ambiguous.')
        # Each split has its native case-specific component limits (including S1C).
        for r in split.to_dict('records'):
            x=float(r['Station x (m)']);component=r['Concrete component']
            lim=case['limits'][component]
            comp,tens=float(lim['compression']),float(lim['tension'][0])
            old=float(r['Final prestress stress (MPa)']);total=float(r['Total stress (MPa)'])
            if component=='Precast beam':
                y=float(r['y from bottom (mm)']);basis=base.basis_at(x)[0].bases['precast_gross']
                if not math.isclose(float(r['Precast A (mm2)']),basis.area_mm2,rel_tol=1e-8):
                    raise ValueError('Final service section basis differs from station model.')
                def ps(m):
                    pe,yp,_=m.prestress(x,'Service stage')
                    return girder_prestress_stress_at_y(basis,Pe_eff_kN=pe,tendon_y_from_bottom_mm=yp,y_from_bottom_mm=y).total_stress_MPa if pe>0 else 0.
                if not math.isclose(ps(base),old,rel_tol=1e-8,abs_tol=1e-7):
                    raise ValueError('Final service baseline Pe stress mismatch.')
                total=total-old+ps(variant)
            elif component!='CIP / topping' or abs(old)>1e-8:
                raise ValueError('Unsupported final service concrete component / prestress basis.')
            dc=stress_ratio(total,comp,tens);n+=1
            if control is None or dc>worst:
                worst=dc;control={'case':name,'x_m':x,'component':component,'fiber':r['Fiber'],'stress_mpa':total,'dc':dc}
    if not n:raise ValueError('No final service points.')
    return {'dc':worst,'points':n,'control':control}


def stage_screen(model,system,breakdown,stage,grid,profile,fc,bars,state,geometry,bar_cache, *, near_end_screen=False):
    rows=opt.stresses(model,system,breakdown,stage,grid,near_end_screen=near_end_screen)
    current=opt.check(rows,profile,fc)
    lim=aux.limits(fc);potential=0.;max_deficit=0.;unverified=0;force_max=0.;max_area=0.
    for top,bottom in zip(rows[::2],rows[1::2]):
        x=top['x'];t,b=top['stress'],bottom['stress']
        # All tension rows need either confirmed zone classification or developed steel.
        if max(t,b)<=0:continue
        key=(x,t,b)
        if key not in bar_cache:
            bar_cache[key]=aux.station(geometry(x),t,b,bars,aux.development_credit(state,x,model.span))
        detail=bar_cache[key]
        force_max=max(force_max,detail['tension_force_kN'])
        if max(t,b)>lim['no_aux_mpa']+1e-9:
            potential=max(potential,detail['potential_deficit_kN'])
            if detail['additional_area_mm2'] is not None:max_area=max(max_area,detail['additional_area_mm2'])
        if detail['verified_resistance_kN']+1e-8<detail['tension_force_kN']:unverified+=1
    req=aux.required_fc(current['tension_mpa'],current['compression_mpa'])
    return {'current_dc':current['dc'],'conditional_dc':max(current['tension_mpa']/lim['bonded_mpa'],current['compression_mpa']/lim['compression_mpa']),
            'required_fc_mpa':req,'potential_deficit_kN':potential,'additional_area_mm2':max_area if bars else None,
            'unverified_tension_stations':unverified,'max_tension_force_kN':force_max,'control':current}


def study(state,*,result,system,breakdowns,profiles,strengths,final_fc,loads):
    opt.validate_scope(state,loads)
    span=aux.positive(result['span_m']);final_fc=aux.positive(final_fc)
    a0=float(system.lifting_point_ratio)
    if not .05<=a0<=.45:raise ValueError('Lifting ratio outside advisor scope.')
    if not any(label=='Precast unit self-weight × lifting IF' and w>0 for label,w in breakdowns[opt.STAGES[1]].component_loads_kN_m):raise ValueError('Automatic lifting self-weight unavailable.')
    base=StationModel(state,span);models={0.:base};excluded=[]
    for delta in (-.5,-.25,.25,.5):
        try:models[delta]=StationModel(opt.sleeve_variant(state,delta),span)
        except (ValueError,TypeError,KeyError) as exc:excluded.append(f'{delta:+.2f} m: {exc}')
    # Section and gravity are invariant under sleeve variants; share caches.
    for m in models.values():
        if m is not base:
            m.geometry_at=base.geometry_at;m.basis_at=base.basis_at;m.area_integrals=base.area_integrals
    ratios=sorted({a0,.05,.06,.08,.10,.12})
    n=min(400,max(100,math.ceil(span/.25)))
    grid={span*i/n for i in range(n+1)}
    for m in models.values():grid.update(m.candidates())
    for a in ratios:grid.update((a*span,(1-a)*span))
    for s in opt.STAGES:
        for case in result['stages'][s]['cases'].values():grid.update(map(float,case['raw']['Station x (m)']))
    if any(not math.isfinite(x) or not 0<=x<=span for x in grid):raise ValueError('Invalid source station.')
    grid=sorted(grid);bars=aux.bars_from_state(state);bar_cache={}
    geometry=lru_cache(maxsize=512)(lambda x:aux.polygon(base.geometry_at(x)[0]))
    service={d:service_screen(result,base,m) for d,m in models.items()}
    native=float(result['stages']['Service stage']['summary']['Utilization'])
    if not math.isclose(service[0.]['dc'],native,rel_tol=1e-7,abs_tol=1e-7):raise ValueError('Final service baseline utilization mismatch.')
    candidates=[]
    for d,m in models.items():
        def evaluate(s,sys):return stage_screen(m,sys,breakdowns[s],s,grid,profiles[s],aux.positive(strengths[s]),bars,state,geometry,bar_cache)
        transfer=evaluate(opt.STAGES[0],system);construction=evaluate(opt.STAGES[2],system)
        for a in ratios:
            lift=evaluate(opt.STAGES[1],replace(system,lifting_point_ratio=a))
            checks=dict(zip(opt.STAGES,(transfer,lift,construction)))
            req=max(transfer['required_fc_mpa'],lift['required_fc_mpa']);req_c=construction['required_fc_mpa']
            deficit=max(c['potential_deficit_kN'] for c in checks.values())
            reasons=[]
            if max(req,req_c)>final_fc+1e-8:reasons.append('Strength target exceeds specified final strength')
            if deficit>1e-8:reasons.append('Additional tensile-zone steel needed at existing grade')
            if service[d]['dc']>1:reasons.append('Final service stress exceeds selected limit')
            status='SCREEN EXCEEDS' if reasons else 'CONDITIONAL REVIEW'
            candidates.append({'a_m':a*span,'a_ratio':a,'delta_m':d,'baseline':a==a0 and d==0,'checks':checks,'release_lift_fc_target_mpa':req,'construction_fc_target_mpa':req_c,'max_potential_deficit_kN':deficit,'service':service[d],'status':status,'reasons':reasons,'changes':int(a!=a0)+int(d!=0)})
    baseline=next(c for c in candidates if c['baseline'])
    for s in opt.STAGES:
        if baseline['checks'][s]['current_dc']+1e-7<float(result['stages'][s]['summary']['Utilization']):raise ValueError('Temporary baseline misses native governing stress.')
    # Rank feasible screens first, then reduce max required strength and steel/service conflicts;
    # no claim of cost optimum; avoid changes on exact ties.
    candidates.sort(key=lambda c:(bool(c['reasons']),max(c['release_lift_fc_target_mpa'],c['construction_fc_target_mpa'])/final_fc,c['max_potential_deficit_kN'],c['service']['dc'],c['changes'],abs(c['delta_m']),abs(c['a_ratio']-a0)))
    return {'candidates':candidates,'stations':len(grid),'max_grid_step_m':span/n,'excluded':excluded,'final_fc_mpa':final_fc,'note':NOTE}
