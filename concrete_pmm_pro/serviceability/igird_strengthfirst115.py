"""Read-only strength-first screen. No changes to strand sleeves or production limits."""
from dataclasses import replace
from functools import lru_cache
import math
from . import igird_auxrebar113 as aux, igird_stageopt112 as opt, igird_coupled114 as joint
from .igird_stage111 import StationModel

NOTE = ('Fixed applied Pe screening, not lifting design approval. Increase actual concrete strength up to specified f\'c first; '
        'keep existing strand layout and sleeves. Conditional AASHTO 9th stress limits require project acceptance and verified bonded auxiliary steel. '
        'Near-end positions below 0.05L are research only (outside current production input range); verify insert edge distances, local bursting, '
        'end-zone / shear, lateral stability, bearing/handling and lifting equipment before adoption. Recalculate losses at actual stage ages; rerun all checks.')


def study(state, *, result, system, breakdowns, profiles, strengths, final_fc, loads, minimum_a_m, target_dc=.95):
    opt.validate_scope(state,loads)
    span=aux.positive(result['span_m']); cap=aux.positive(final_fc)
    a0=float(system.lifting_point_ratio)*span
    lower=aux.positive(minimum_a_m)
    if not math.isfinite(target_dc) or not .5<=target_dc<=1.:raise ValueError('Target D/C must be 0.50–1.00.')
    if not .01*span<=lower<=a0 or a0>.45*span:
        raise ValueError('Trial minimum must be between 0.01L and the current lifting distance.')
    if not any(label=='Precast unit self-weight × lifting IF' and w>0 for label,w in breakdowns[opt.STAGES[1]].component_loads_kN_m):
        raise ValueError('Automatic lifting self-weight unavailable.')
    model=StationModel(state,span)
    n=min(400,max(100,math.ceil(span/.25)))
    # Evaluate actual rounded design locations; keep off-grid original solely for audit.
    first=math.ceil((lower-1e-9)*20);last=math.floor((a0+1e-9)*20)
    if last-first>400:raise ValueError('Trial range too wide; reduce range to at most 20 m.')
    distances=sorted({i/20 for i in range(first,last+1)}|{a0})
    grid={span*i/n for i in range(n+1)}|set(model.candidates())
    for a in distances:grid.update((a,span-a))
    for stage in opt.STAGES:
        for case in result['stages'][stage]['cases'].values():grid.update(map(float,case['raw']['Station x (m)']))
    if any(not math.isfinite(x) or not 0<=x<=span for x in grid):raise ValueError('Invalid source station.')
    grid=sorted(grid); bars=aux.bars_from_state(state); cache={}
    geometry=lru_cache(maxsize=512)(lambda x:aux.polygon(model.geometry_at(x)[0]))
    def evaluate(stage,sys,near=False):
        return joint.stage_screen(model,sys,breakdowns[stage],stage,grid,profiles[stage],aux.positive(strengths[stage]),bars,state,geometry,cache,near_end_screen=near)
    transfer=evaluate(opt.STAGES[0],system);construction=evaluate(opt.STAGES[2],system)
    service=joint.service_screen(result,model,model)
    native=float(result['stages']['Service stage']['summary']['Utilization'])
    if not math.isclose(service['dc'],native,rel_tol=1e-7,abs_tol=1e-7):raise ValueError('Final service baseline mismatch.')
    candidates=[]
    for a in distances:
        near=a/span < .05-1e-10
        lift=evaluate(opt.STAGES[1],replace(system,lifting_point_ratio=a/span),near)
        checks=dict(zip(opt.STAGES,(transfer,lift,construction)))
        target={s:max(aux.positive(strengths[s]), (v['control']['tension_mpa']/(aux.K_AUX*target_dc))**2, v['control']['compression_mpa']/(.65*target_dc)) for s,v in checks.items()}
        # Do not imply concrete strength can fall after release.
        for prev,s in zip(opt.STAGES,opt.STAGES[1:]):target[s]=max(target[s],target[prev])
        rounded={s:math.ceil(v-1e-9) for s,v in target.items()}
        reasons=[]
        if max(rounded.values())>cap+1e-8:reasons.append('Strength target exceeds specified final f\'c')
        if max(v['potential_deficit_kN'] for v in checks.values())>1e-8:reasons.append('Potential auxiliary steel deficit')
        if service['dc']>1:reasons.append('Existing final service exceeds selected limit')
        # Near-end is deliberately not ranked as an adoptable recommendation.
        status='SCREEN EXCEEDS' if reasons else 'NEAR-END REVIEW' if near else 'CONDITIONAL REVIEW'
        if abs(a*20-round(a*20))>1e-7:status='BASELINE ONLY'
        dc_target=max(lift['control']['tension_mpa']/aux.limits(rounded[opt.STAGES[1]])['bonded_mpa'],lift['control']['compression_mpa']/aux.limits(rounded[opt.STAGES[1]])['compression_mpa'])
        candidates.append(dict(a_m=a,baseline=abs(a-a0)<1e-9,near_end=near,checks=checks,targets=target,rounded_targets=rounded,lifting_dc_at_target=dc_target,
            lifting_dc_at_cap=max(lift['control']['tension_mpa']/aux.limits(cap)['bonded_mpa'],lift['control']['compression_mpa']/aux.limits(cap)['compression_mpa']),status=status,reasons=reasons))
    baseline=next(c for c in candidates if c['baseline'])
    for s in opt.STAGES:
        if baseline['checks'][s]['current_dc']+1e-7<float(result['stages'][s]['summary']['Utilization']):raise ValueError('Baseline misses native governing stress.')
    # Prefer fixed details, then the smallest lifting change that fits the strength cap.
    candidates.sort(key=lambda c:(c['status'] not in ('CONDITIONAL REVIEW','NEAR-END REVIEW'),abs(c['a_m']-a0),max(c['targets'].values())))
    return dict(candidates=candidates,stations=len(grid),final_fc_mpa=cap,service=service,target_dc=target_dc,note=NOTE)
