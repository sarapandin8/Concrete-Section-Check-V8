"""Station-resolved elastic I-girder SLS preview; no loss solver or saved results.

AASHTO 9th-edition scope: reuse the existing 60db transfer-ramp assumption
from I-girder flexure. The preview is not an end-zone or staged-history check.
"""
from __future__ import annotations
from functools import lru_cache
import math
import re
from scipy.integrate import quad
from concrete_pmm_pro.analysis import igird_end_sections as ends
from concrete_pmm_pro.core.models import SectionGeometry
from concrete_pmm_pro.core.design_code import workflow_project_code_edition_from_session, workflow_project_design_code_from_session
from concrete_pmm_pro.geometry.summary import summarize_geometry
from .girder_workflow import build_girder_service_stress_basis_options
from .girder_prestress_station import active_girder_strand_rows, debonded_strand_numbers_for_row

VERSION = 'IGIRDER.STAGEVERIFY111'
NOTE = ('Station-local elastic preview: solid/taper/I geometry; 60db linear transfer '
        'ramp from each physical bond start using applied stage Pe; automatic gravity '
        'integrates local girder area. Review actual bearing/lifting locations, '
        'transfer/bond details, end-zone stresses and loss history before design acceptance.')
FORCE = {'Transfer stage':'Pe_transfer/strand_kN','Lifting stage':'Pe_transfer/strand_kN',
         'Construction stage':'Pe_construction/strand_kN','Service stage':'Pe_eff_final/strand_kN'}


def enabled(state):
    return (state.get('section_preset_key') == 'parametric_i_girder'
            and workflow_project_design_code_from_session(state) == 'AASHTO LRFD'
            and '9th' in workflow_project_code_edition_from_session(state))


def finite(value, name, *, positive=False):
    try: n=float(value)
    except (ValueError, TypeError, OverflowError): raise ValueError(f'{name} is missing or invalid.') from None
    if isinstance(value,bool) or not math.isfinite(n) or (n <= 0 if positive else n < 0):
        raise ValueError(f'{name} is missing or invalid.')
    return n


class StationModel:
    def __init__(self, state, span):
        self.span = finite(span,'Span',positive=True)
        self.geometry = state.get('section_geometry')
        if isinstance(self.geometry,dict): self.geometry=SectionGeometry.model_validate(self.geometry)
        if not isinstance(self.geometry,SectionGeometry): raise ValueError('I-girder geometry is unavailable.')
        self.params = state.get('section_parameters') or {}
        self.profile = ends.profile(state,self.geometry,self.span) if ends.enabled(state) else None
        self.boundaries = self.profile.boundaries if self.profile else (0.,self.span)
        if self.boundaries[0] != 0. or self.boundaries[-1] != self.span:
            raise ValueError('Station-local automatic SLS preview requires physical cut ends 0 and L; review custom support and load axes.')
        settings=state.get('igird_flexure_development_settings') or (state.get('project_metadata') or {}).get('igird_flexure_development_settings') or {}
        if any(finite(settings.get(k,0),k)>0 for k in ('left_extension_m','right_extension_m')):
            raise ValueError('Review strand extension / actual physical bond starts before station-local SLS.')
        self.geometry_at=lru_cache(maxsize=512)(self.geometry_at)
        self.basis_at=lru_cache(maxsize=512)(self.basis_at)
        self.area_integrals=lru_cache(maxsize=1024)(self.area_integrals)
        depth=summarize_geometry(self.geometry).depth_mm
        self.groups=[]
        rows=active_girder_strand_rows(state.get('girder_strand_layout_table'))
        if not rows and state.get('section_has_prestressing_steel'):
            raise ValueError('Active I-girder strand layout is missing.')
        for row in rows:
            name=str(row.get('Group ID') or 'strand group')
            count=finite(row.get('No. Strands'),name+' strand count',positive=True)
            if not count.is_integer(): raise ValueError(name+': non-integer strand count.')
            db=re.search(r'\d+(?:\.\d+)?',str(row.get('Strand Size') or ''))
            if not db: raise ValueError(name+': strand diameter unavailable.')
            lt=.060*finite(db.group(),name+' diameter',positive=True)
            y=finite(row.get('y_mm_from_bottom'),name+' strand elevation')
            if y > depth:
                raise ValueError(name+': strand elevation outside precast section.')
            selected=len(debonded_strand_numbers_for_row(row))
            for n,debonded in ((int(count)-selected,False),(selected,True)):
                if not n: continue
                left=finite(row.get('Left debond m',0),name+' left debond') if debonded else 0.
                right=self.span-(finite(row.get('Right debond m',0),name+' right debond') if debonded else 0.)
                if left>=right: raise ValueError(name+': no bonded length remains.')
                self.groups.append((name,n,y,left,right,lt,row))

    def geometry_at(self,x):
        if not math.isfinite(x) or not 0 <= x <= self.span: raise ValueError('SLS station outside physical girder.')
        if self.profile: return ends.section_at(self.geometry,self.profile,x)
        return self.geometry,{'Section region':'I SECTION','Solid fill fraction':0.,'Section Acp mm2':summarize_geometry(self.geometry).area_mm2}

    def basis_at(self,x):
        g,trace=self.geometry_at(x)
        b=build_girder_service_stress_basis_options(g,self.params)
        if 'precast_gross' not in b.bases: raise ValueError('No local precast SLS basis.')
        return b,trace

    def candidates(self):
        x=set(self.boundaries)
        for _,_,_,a,b,lt,_ in self.groups:
            x.update((a,b,min(a+lt,(a+b)/2),max(b-lt,(a+b)/2)))
        return sorted(x)

    def prestress(self,x,stage):
        force=moment=0.; groups=[]
        for name,n,y,a,b,lt,row in self.groups:
            pe=finite(row.get(FORCE[stage]),name+' '+FORCE[stage],positive=True)
            factor=max(0.,min(1.,min(x-a,b-x)/lt))
            p=n*pe*factor
            force+=p;moment+=p*y
            if p>0: groups.append(name)
        return force,(moment/force if force>0 else None),', '.join(dict.fromkeys(groups))

    def area_integrals(self,x):
        """Integrate area and first moment along the member, split at end transitions."""
        if not 0 <= x <= self.span: raise ValueError('Gravity station outside physical girder.')
        def area(z): return float(self.geometry_at(z)[1]['Section Acp mm2'])/1e6
        points=[z for z in self.boundaries if 0 < z < x]
        if x==0: return 0.,0.
        integrals = (quad(area,0,x,points=points,epsabs=1e-8),
                     quad(lambda z:z*area(z),0,x,points=points,epsabs=1e-8))
        if any(not math.isfinite(v) or not math.isfinite(err) or err > max(1e-7,abs(v)*1e-6) for v,err in integrals):
            raise ValueError('Local gravity integration did not converge to the preview tolerance.')
        return tuple(v for v,err in integrals)

    def gravity(self,x,breakdown,system,stage, *, near_end_screen=False):
        # Existing load switches and all uniform deck/SDL components remain authoritative.
        density=finite(system.concrete_unit_weight_kN_m3,'Unit weight',positive=True)
        uniform=0.;factor=0.
        for label,w in breakdown.component_loads_kN_m:
            if label=='Girder self-weight': factor=1.
            elif label=='Precast unit self-weight × lifting IF': factor=max(float(system.lifting_impact_factor),1.)
            else: uniform+=float(w)
        def load(z):
            a,q=self.area_integrals(z) if factor else (0.,0.)
            return density*factor*a+uniform*z,density*factor*q+uniform*z*z/2
        total,first=load(self.span); wx,qx=load(x)
        a,b=0.,self.span
        if stage=='Lifting stage':
            ratio=finite(system.lifting_point_ratio,'Lifting point ratio',positive=True)
            from .girder_sls_load_components import lifting_ratio_for_span, project_lifting_max_m
            ratio = lifting_ratio_for_span(ratio, self.span)
            if getattr(system, "lifting_distance_m", None) is not None:
                if ratio*self.span > project_lifting_max_m(self.span)+1e-10:
                    raise ValueError("Lifting point exceeds drawing note 5 maximum.")
            elif not (.01 if near_end_screen else .05) <= ratio <= .45:
                raise ValueError("Lifting ratio outside legacy model range.")
            a=ratio*self.span;b=self.span-a
        rb=(first-total*a)/(b-a);ra=total-rb
        m=-x*wx+qx+ra*max(0.,x-a)+rb*max(0.,x-b)
        v=-wx+(ra if x>=a else 0.)+(rb if x>=b else 0.)
        local_w=density*factor*self.geometry_at(x)[1]['Section Acp mm2']/1e6+uniform
        return m,v,local_w


def model(state,span):
    return StationModel(state,span) if enabled(state) else None
