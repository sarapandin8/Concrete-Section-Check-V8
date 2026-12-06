"""Temporary-stage sensitivity only. Read-only; fixed applied Pe, no design approval.
Uses the same station model and elastic stress kernels as STAGEVERIFY111.
"""
from dataclasses import replace
import math
import pandas as pd
from .igird_stage111 import StationModel, enabled
from .girder_prestress_station import debonded_strand_numbers_for_row, active_girder_strand_rows
from .girder_stress import run_basic_girder_service_stress
from .girder_prestress import run_girder_prestress_stress_effect
from .igird_loss_span110 import issue
from .girder_sls_load_components import project_lifting_max_m

STAGES = ('Transfer stage','Lifting stage','Construction stage')
NOTE = ('Sensitivity screening only: symmetric two-point lift, automatic gravity and fixed applied stage Pe. '
        'No loss recalculation, lifting stability, insert/anchorage, bursting, cracking, ULS or final-service '
        'recheck. Candidate sleeve changes require new loss/development and all-stage design checks. '
        'Finite station grid, not a continuous-extrema guarantee. No model changes are applied.')


def validate_scope(state, loads):
    if not enabled(state): raise ValueError('Advisor supports AASHTO LRFD 9th Edition precast I-girders only.')
    if issue(state): raise ValueError(issue(state))
    from concrete_pmm_pro.io.girder_sls_import import contract
    for r in loads:
        if r.get('Stage') not in STAGES: continue
        if contract(r): raise ValueError('Imported temporary-stage loads are outside advisor scope.')
        for f in ('N','Mx','My','Vy','Vx','T'):
            try: v=float(r.get(f,0.))
            except (ValueError,TypeError): raise ValueError('Temporary-stage load inputs must be numeric.') from None
            if not math.isfinite(v) or v != 0.: raise ValueError('Nonzero or missing temporary-stage external loads: advisor requires automatic loads only.')


def sleeve_variant(state, delta):
    table=pd.DataFrame(state.get('girder_strand_layout_table')).copy(deep=True)
    changed=0
    for i,r in table.iterrows():
        if not active_girder_strand_rows([r.to_dict()]): continue
        if not debonded_strand_numbers_for_row(r): continue
        for key in ('Left debond m','Right debond m'):
            old=float(r.get(key,0.))
            if old>0:
                if old+delta<=0: raise ValueError('Candidate removes an existing sleeve; excluded.')
                span=float(state.get('section_parameters',{}).get('girder_length_mm',0))/1000
                if span<=0 or old+delta>.20*span+1e-9: raise ValueError('Sleeve alternative exceeds 0.20L; AASHTO 5.9.4.3.3(G). Verified ld bound also required.')
                table.at[i,key]=old+delta;changed+=1
    if not changed: raise ValueError('No existing debonded lengths to vary.')
    return {**state,'girder_strand_layout_table':table}


def stresses(model, system, breakdown, stage, stations, *, near_end_screen=False):
    rows=[]
    for x in stations:
        basis=model.basis_at(x)[0].bases['precast_gross']
        m,_,_=model.gravity(x,breakdown,system,stage,near_end_screen=near_end_screen)
        pe,y,_=model.prestress(x,stage)
        external=run_basic_girder_service_stress(basis,N_kN=0.,M_kNm=m)
        ps=run_girder_prestress_stress_effect(basis,Pe_eff_kN=pe,tendon_y_from_bottom_mm=y) if pe>0 else None
        for fiber in ('top','bottom'):
            a=getattr(external,fiber).total_stress_MPa
            b=getattr(ps,fiber).total_stress_MPa if ps else 0.
            if not math.isfinite(a+b): raise ValueError('Non-finite scenario stress.')
            rows.append({'x':x,'fiber':fiber,'stress':a+b,'gravity':a,'prestress':b})
    return rows


def check(rows, profile, fc):
    comp=float(profile.compression_limit_MPa(fc));tens=float(profile.tension_allowable_MPa(fc))
    if not all(math.isfinite(v) and v>=0 for v in (comp,tens)): raise ValueError('Invalid stress limit.')
    def dc(v,l): return v/l if l>0 else math.inf if v>1e-9 else 0.
    top=max(rows,key=lambda r:r['stress']);bot=min(rows,key=lambda r:r['stress'])
    td=dc(max(0.,top['stress']),tens);cd=dc(max(0.,-bot['stress']),comp)
    control=top if td>=cd else bot
    return {**control,'demand':'Tension' if td>=cd else 'Compression','dc':max(td,cd),
            'tension_mpa':max(0.,top['stress']),'compression_mpa':max(0.,-bot['stress']),
            'tension_limit':tens,'compression_limit':comp,'tension_dc':td,'compression_dc':cd,
            'strength_mpa':fc,'status':'Preview FAIL' if max(td,cd)>1. else 'REVIEW'}


def lifting_variant(system, ratio, span):
    """Carry the absolute distance and its derived ratio together."""
    return replace(system, lifting_point_ratio=ratio,
                   lifting_distance_m=ratio*span if system.lifting_distance_m is not None else None)


def lifting_ratios(system, span, legacy):
    """All advisors respect the same project distance cap."""
    a0=float(system.lifting_point_ratio)
    if system.lifting_distance_m is not None:
        upper=project_lifting_max_m(span)
        if not 0<a0*span<=upper+1e-10:
            raise ValueError("Current lifting point exceeds project limit.")
        return sorted({a0,upper/span}|{i/20/span for i in range(1,math.floor((upper+1e-9)*20)+1)})
    if not .05<=a0<=.45:
        raise ValueError("Lifting ratio outside legacy model range.")
    return sorted({a0}|{v for v in legacy if .05<=v<=.45})


def study(state, *, span, system, breakdowns, profiles, strengths, final_fc, loads, native_stations=()):
    validate_scope(state,loads)
    span=float(span);base=StationModel(state,span)
    a0=float(system.lifting_point_ratio)
    if not math.isfinite(final_fc) or final_fc<=0: raise ValueError('Final concrete strength unavailable.')
    if any(not math.isfinite(float(strengths[s])) or float(strengths[s])<=0 for s in STAGES): raise ValueError('Invalid stage strength.')
    if not any(label=='Precast unit self-weight × lifting IF' and w>0 for label,w in breakdowns[STAGES[1]].component_loads_kN_m):
        raise ValueError('Automatic lifting self-weight unavailable.')
    # Deliberately bounded screen near existing layout, not an unrestricted optimizer.
    ratios=lifting_ratios(system,span,(.05,.06,.08,.10,.12,.15,.18,.20))
    variants=[];excluded=[]
    for delta in (-.5,-.25,.25,.5):
        try: variants.append((delta,StationModel(sleeve_variant(state,delta),span)))
        except (ValueError,TypeError,KeyError) as exc: excluded.append(f'{delta:+g} m: {exc}')
    # Identical station universe for fair comparisons; include all discontinuities and supports.
    n=min(400,max(100,math.ceil(span/.25)))
    grid={span*i/n for i in range(n+1)}|set(base.candidates())|set(native_stations)
    for r in ratios: grid.update((span*r,span*(1-r)))
    for _,m in variants: grid.update(m.candidates())
    grid=sorted(x for x in grid if math.isfinite(x) and 0<=x<=span)
    base_rows={s:stresses(base,system,breakdowns[s],s,grid) for s in STAGES}
    baseline={s:check(base_rows[s],profiles[s],strengths[s]) for s in STAGES}
    candidates=[]
    def append(kind,label,checks,**extra):
        candidates.append({'kind':kind,'label':label,'checks':checks,'worst_dc':max(c['dc'] for c in checks.values()),**extra})
    append('baseline','Current inputs',baseline,a_m=span*a0)
    for r in ratios:
        if abs(r-a0)<1e-8: continue
        c=dict(baseline);s=STAGES[1]
        c[s]=check(stresses(base,lifting_variant(system,r,span),breakdowns[s],s,grid),profiles[s],strengths[s])
        append('lifting',f'a/L = {r:.3f}',c,a_m=span*r)
    for delta,m in variants:
        c={s:check(stresses(m,system,breakdowns[s],s,grid),profiles[s],strengths[s]) for s in STAGES}
        append('debond',f'Existing sleeves {delta:+.2f} m',c,delta_m=delta)
    # Strength sensitivity changes limits only, never forces or selected profile.
    for fc in sorted({min(final_fc,max(strengths[s] for s in STAGES[:2])+d) for d in (5.,10.)}):
        if fc<=max(strengths[s] for s in STAGES[:2]): continue
        c=dict(baseline)
        for s in STAGES[:2]: c[s]=check(base_rows[s],profiles[s],fc)
        append('strength',f"Release/lift limit at {fc:g} MPa",c,fc_mpa=fc)
    return {'candidates':candidates,'stations':len(grid),'max_grid_step_m':span/n,'excluded':excluded,'note':NOTE}
