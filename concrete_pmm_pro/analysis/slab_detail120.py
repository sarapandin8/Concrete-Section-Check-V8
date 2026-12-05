"""Read-only longitudinal supplemental-bar detailing screen for zoning119.
No final anchorage, bar bending schedule, or production result credit.
"""
from __future__ import annotations
import math
import numpy as np
import pandas as pd
from . import slab_aashto63 as code, slab_advisor118 as advisor, slab_design66 as design
from .slab_shell56 import GROUPS

VERSION='SLAB.DETAIL120'
SCOPE=('Rectangular straight deck, full-width longitudinal zones; continuous original mats, at most one extra bar in each original longitudinal gap. '
       'AASHTO LRFD 9th Ed. 5.10.8.1.2a and 5.10.8.2.1: trial extension max(d, 15db, model length/20, straight ld reference). '
       'Model length is a conservative clear-span proxy only if it contains the full clear span. '
       'No credit for supplemental bars outside design cores; endpoint anchorage, continuing-bar development, partial bond, '
       'negative-moment/support detailing, laps, crack control, fatigue, punching and actual bar counts remain REVIEW. '
       'Projected area quantities, not a BBS. No application to project.')
TOL=2e-5

def _rectangle(result):
    g=result['geometry']; axes=[np.asarray(v['long'],float)[:2] for v in g.parent_axes.values()]
    if not axes or any(not np.isfinite(a).all() or np.linalg.norm(a)<1e-10 for a in axes):raise ValueError('Longitudinal axis unavailable')
    u=axes[0]/np.linalg.norm(axes[0]);v=np.array([-u[1],u[0]])
    if any(abs(u@(a/np.linalg.norm(a)))<1-1e-6 for a in axes):raise ValueError('Straight common axis required')
    boxes={}
    for e,p in g.elements.items():
        p=np.asarray(p,float)[:,:2]; x=p@u;y=p@v
        if len(p)!=4 or not np.isfinite(p).all():raise ValueError('Rectangular quadrilateral mesh required')
        a,b,c,d=min(x),max(x),min(y),max(y)
        if min(b-a,d-c)<=TOL:raise ValueError('Degenerate mesh')
        corners=[(round(float((xx-a)/(b-a))),round(float((yy-c)/(d-c)))) for xx,yy in zip(x,y)]
        if len(set(corners))!=4 or any(min(abs(xx-a),abs(xx-b))>TOL or min(abs(yy-c),abs(yy-d))>TOL for xx,yy in zip(x,y)):raise ValueError('Axis-aligned rectangular elements required')
        area=abs(float(x@np.roll(y,-1)-y@np.roll(x,-1)))/2
        if abs(area-(b-a)*(d-c))>TOL*max(1.,b-a,d-c):raise ValueError('Invalid polygon order')
        boxes[e]=(float(a),float(b),float(c),float(d))
    if not boxes or set(result['rows'].AreaElem)!=set(boxes):raise ValueError('Mesh/source coverage incomplete')
    lo=min(a for a,b,c,d in boxes.values());hi=max(b for a,b,c,d in boxes.values());vl=min(c for a,b,c,d in boxes.values());vh=max(d for a,b,c,d in boxes.values())
    # Sweep elementary x intervals and require exact non-overlapping y coverage.
    xs=sorted(set(round(x,6) for a,b,c,d in boxes.values() for x in (a,b)))
    if len(xs)*len(boxes)>2_000_000:raise ValueError('Mesh exceeds rectangular coverage budget')
    for a,b in zip(xs,xs[1:]):
        if b-a<=TOL:continue
        mid=(a+b)/2; strips=sorted((c,d) for x,y,c,d in boxes.values() if x<mid<y)
        end=vl
        for c,d in strips:
            if abs(c-end)>TOL:raise ValueError('Mesh has a gap or overlap; quantity withheld')
            end=d
        if abs(end-vh)>TOL:raise ValueError('Mesh has a gap; quantity withheld')
    return hi-lo,vh-vl,lo,u,{e:(a-lo,b-lo) for e,(a,b,c,d) in boxes.items()}


def _merge(intervals):
    out=[]
    for a,b in sorted(intervals):
        if out and a<=out[-1][1]+TOL:out[-1]=(out[-1][0],max(b,out[-1][1]))
        else:out.append((a,b))
    return out


def study(result,zoning,parameters):
    L,W,origin,u,boxes=_rectangle(result); zones=zoning['zones']; original=result['steel']
    if not zones or not math.isfinite(zoning['target']):raise ValueError('Calculate a feasible zoning first')
    target=zoning['target']; h=result['rows']['Thickness (mm)'].to_numpy(float)
    if not np.isfinite(h).all() or min(h)<=0:raise ValueError('Thickness unavailable')
    if len(result['support_faces']):
        hf=result['support_faces']['Thickness (mm)'].to_numpy(float)
        if not np.isfinite(hf).all() or min(hf)<=0:raise ValueError('Support-face thickness unavailable')
        h=np.r_[h,hf]
    if not result['rows'].index.is_unique or not result['support_faces'].index.is_unique:raise ValueError('Source identity is not unique')
    if abs(zones[0]['start'])>TOL or abs(zones[-1]['end']-L)>TOL:raise ValueError('Zone range differs from deck')
    covered=set(); cores=[[],[]]; layouts=[]; last=0.
    for z in zones:
        s=z['steel']; a,b=z['start'],z['end']; elems=set(z['elements'])
        if abs(a-last)>TOL or b<=a or covered&elems or elems!={e for e,(x,y) in boxes.items() if x>=a-TOL and y<=b+TOL}:raise ValueError('Zone partition invalid')
        covered|=elems;last=b
        if not np.allclose(s.diameter,original.diameter) or not np.allclose(s.centre,original.centre) or not np.allclose(s.fy,original.fy) or s.fc!=original.fc:raise ValueError('Fixed original material, size and mat levels required')
        if not np.allclose(s.spacing[2:],original.spacing[2:]):raise ValueError('Transverse spacing changes require separate detailing')
        p=original.spacing.copy()
        for i in (0,1):
            if s.spacing[i]>p[i]+TOL:raise ValueError('Original continuous mats must be preserved')
            if s.spacing[i]<p[i]-TOL:
                if s.spacing[i]<p[i]/2-TOL:raise ValueError('More than one supplemental bar per gap requires staggered cutoff design')
                p[i]/=2;cores[i].append((a,b))
        layouts.append(design.with_spacing(original,p))
    if covered!=set(boxes):raise ValueError('Incomplete zone coverage')
    if len(result['rows'])+len(result['support_faces'])>20000:raise ValueError('Source exceeds detailing replay budget')
    # Reference ld at densest proposed grid. No confinement or excess As reduction.
    dense=design.with_spacing(original,np.min([s.spacing for s in layouts],axis=0));ld,_=code.development_reference(h,dense)
    ext=[];schedule=[];intervals=[]
    for i in (0,1):
        l=float(np.max(ld[:,i]));d=float(max(h)-original.centre[i]); e=max(d,15*original.diameter[i],L*1000/20,l)
        # Round up, never down, to a constructible 50 mm length.
        e=math.ceil(e/50-1e-12)*50/1000;ext.append(e)
        merged=_merge([(max(0,a-e),min(L,b+e)) for a,b in cores[i]]);intervals.append(merged)
        for j,(a,b) in enumerate(merged):
            related=[(x,y) for x,y in cores[i] if x<=b+TOL and y>=a-TOL]
            x=min(q[0] for q in related);y=max(q[1] for q in related)
            kg=(b-a)*W*original.area[i]*.00785
            schedule.append({'Mat':GROUPS[i],'Mark':f'S{i+1}-{j+1:02d}','Core from (m)':x,'Core to (m)':y,'Start (m)':a,'End (m)':b,
                'DB (mm)':float(original.diameter[i]),'Additional spacing (mm)':float(original.spacing[i]),'Combined spacing (mm)':float(original.spacing[i]/2),
                'ld reference (mm)':l,'Extension target (m)':e,'Left extension (m)':x-a,'Right extension (m)':b-y,
                'Edge / anchorage review':bool(a<=TOL or b>=L-TOL or x-a<e-TOL or b-y<e-TOL),'Nominal extra kg':kg,'Status':'REVIEW REQUIRED'})
    # Recheck all theoretical cores on aligned grid. Extension bars are not credited
    # until fully developed; check both nominal core layout and denser overlap layouts.
    rows=result['rows']; faces=result['support_faces']; fp=faces[['X (m)','Y (m)']].to_numpy(float)@u-origin if len(faces) else np.array([])
    if len(fp) and (not np.isfinite(fp).all() or min(fp)<-TOL or max(fp)>L+TOL):raise ValueError('Support-face position outside deck')
    checks=[];seen=set();face_seen=set()
    def run(a,b,s,kind,elem=None):
        # Whole intersecting elements are conservatively replayed on each applicable layout.
        if elem is None:elem={e for e,(x,y) in boxes.items() if x<b-TOL and y>a+TOL}
        rr=rows.loc[rows.AreaElem.isin(elem)];ff=faces.loc[(fp>=a-TOL)&(fp<=b+TOL)] if len(faces) else faces
        if rr.empty:raise ValueError('No native records in detailing interval')
        seen.update(rr.index);face_seen.update(ff.index)
        try:
            ev=advisor.evaluate({**result,'rows':rr,'support_faces':ff},s,parameters)
            dc=ev['max_dc'];ok=ev['known_numeric_within_limits'] and dc<=target+1e-10;reason=''
        except (ValueError,ArithmeticError) as exc:dc=math.inf;ok=False;reason=str(exc)
        checks.append({'Type':kind,'From (m)':a,'To (m)':b,**{g:f'DB{d:g}@{p:g}' for g,d,p in zip(GROUPS,s.diameter,s.spacing)},'Max known D/C':dc,'Native rows':len(rr),'Face rows':len(ff),'Within numeric target':bool(ok),'Reason':reason})
    for z,s in zip(zones,layouts):run(z['start'],z['end'],s,'Core grid',z['elements'])
    bounds=sorted(set([0.,L]+[p for v in intervals for ab in v for p in ab]+[p for z in zones for p in (z['start'],z['end'])]))
    for a,b in zip(bounds,bounds[1:]):
        if b-a<=TOL:continue
        mid=(a+b)/2; p=original.spacing.copy()
        for i in (0,1):
            if any(x<=mid<=y for x,y in intervals[i]):p[i]/=2
        base=next(s for z,s in zip(zones,layouts) if z['start']-TOL<=mid<=z['end']+TOL)
        # If the actual extension grid differs, replay it as a supplementary screen.
        if not np.allclose(p,base.spacing):run(a,b,design.with_spacing(original,p),'Extension grid')
    if seen!=set(rows.index) or face_seen!=set(faces.index):raise ValueError('Incomplete detailing replay coverage')
    base_mass=L*W*float(original.area.sum())*.00785; extra=sum(s['Nominal extra kg'] for s in schedule)
    ok=all(c['Within numeric target'] for c in checks)
    return {'version':VERSION,'status':'REVIEW REQUIRED' if ok else 'PREVIEW FAIL / TARGET NOT MET','schedule':pd.DataFrame(schedule),'checks':pd.DataFrame(checks),'length':L,'width':W,
        'core_intervals':cores,'supplement_intervals':intervals,'base_mass':base_mass,'extra_mass':extra,'detail_mass':base_mass+extra,
        'uniform_mass':zoning['uniform_mass'],'theoretical_zoned_mass':zoning['zoned_mass'],'native_covered':len(seen),'face_covered':len(face_seen),'target':target,'scope':SCOPE,'applied_to_project':False,'full_deck_acceptance':False}
