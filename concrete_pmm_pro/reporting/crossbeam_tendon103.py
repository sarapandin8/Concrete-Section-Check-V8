"""Read-only, source-qualified adapter to the native Tendon Profile views."""
from math import isfinite
from collections.abc import Mapping
from concrete_pmm_pro.crossbeam.section_library import (canonical_section_definitions, geometry_parameter_names, section_property_records, CROSSBEAM_SOLID_PRESET_KEY, CROSSBEAM_HOLLOW_PRESET_KEY)
from concrete_pmm_pro.crossbeam.tendon import validate_tendon_profile, validate_tendon_system, PROFILE_ROLE_OPTIONS
from concrete_pmm_pro.crossbeam.tendon_persistence import CB_PROFILE_ROWS_KEY, CB_TENDON_SYSTEM_ROWS_KEY
from concrete_pmm_pro.visualization.crossbeam_tendon import _plan_figure, _profile_figure
from .source_digest import source_digest

SOURCE_KEYS = ('crossbeam_ui1_length_m', 'crossbeam_ui1_segment_layout_rows',
               'crossbeam_seclib1_definitions', CB_PROFILE_ROWS_KEY, CB_TENDON_SYSTEM_ROWS_KEY,
               'crossbeam_ptloss3b1_construction_method')

def source_signature(state):
    return source_digest({k:state.get(k) for k in SOURCE_KEYS})

def prepare(state):
    """Do not run UI initialization, migrate unresolved IDs or fill missing coordinates."""
    def blocked(message): return None, [message]
    try:
        length=float(state.get(SOURCE_KEYS[0]))
        if not isfinite(length) or length <= 0: return blocked('Member length is invalid.')
        raw_segments, raw_defs, raw_points, raw_system = (state.get(k) for k in SOURCE_KEYS[1:5])
        if not all(isinstance(v,(list,tuple)) and v and all(isinstance(r,Mapping) for r in v) for v in (raw_segments,raw_defs,raw_points,raw_system)):
            return blocked('Explicit section, segment, tendon and profile records are required.')
        for row in raw_defs:
            preset=row.get('Preset key'); parameters=row.get('Parameters')
            if not row.get('Section ID') or preset not in (CROSSBEAM_SOLID_PRESET_KEY,CROSSBEAM_HOLLOW_PRESET_KEY) or not isinstance(parameters,Mapping):
                return blocked('Section geometry identity or parameters are missing.')
            if any(k not in parameters or not isfinite(float(parameters[k])) for k in geometry_parameter_names(preset)):
                return blocked('Section geometry parameters are incomplete or invalid.')
        definitions=canonical_section_definitions(raw_defs)
        by_id={d['Section ID']:d for d in definitions}
        if len(by_id)!=len(raw_defs): return blocked('Section IDs are ambiguous.')
        segments=[]
        for row in raw_segments:
            sid=row.get('Section ID'); definition=by_id.get(sid)
            if not definition or not row.get('Segment'): return blocked('A segment has no explicit valid Section ID or label.')
            a,b=float(row.get('x_start_m',row.get('s_start (m)'))),float(row.get('x_end_m',row.get('s_end (m)')))
            if not all(isfinite(v) for v in (a,b)) or b<=a: return blocked('Invalid segment extent.')
            if state.get(SOURCE_KEYS[5])=='Cast-in-Place' and definition['Section role']!='Solid': return blocked('CIP layout contains a non-solid zone.')
            segments.append({**row,'x_start_m':a,'x_end_m':b,'Section role':definition['Section role']})
        used_ids={r['Section ID'] for r in segments}
        if any(r['Status'] not in {'READY','REVIEW'} or r['Centroid from top mm'] is None for r in section_property_records(definitions) if r['Section ID'] in used_ids):
            return blocked('Assigned section geometry is invalid.')
        segments.sort(key=lambda r:(r['x_start_m'],r['x_end_m']))
        tol=max(1e-6,length*1e-6)
        if abs(segments[0]['x_start_m'])>tol or abs(segments[-1]['x_end_m']-length)>tol or any(abs(a['x_end_m']-b['x_start_m'])>tol for a,b in zip(segments,segments[1:])):
            return blocked('Segment layout does not cover the full member continuously.')
        # Prevent canonical helpers from silently substituting missing coordinates.
        for row in raw_points:
            if not all(row.get(k) is not None and isfinite(float(row[k])) for k in ('s (m)','x lateral (mm)','dtop (mm)')) or not all(row.get(k) for k in ('Tendon ID','Point','Curve role')):
                return blocked('Incomplete or invalid tendon profile coordinates or identity.')
        if any(str(r.get('Curve role')).strip() not in PROFILE_ROLE_OPTIONS for r in raw_points): return blocked('Unknown profile curve role.')
        if any('Active' not in r or not isinstance(r['Active'],bool) for r in raw_system): return blocked('Tendon activation is not explicitly recorded.')
        system,errors,warnings=validate_tendon_system(raw_system)
        points,pe,pw=validate_tendon_profile(raw_points,system,length_m=length,segment_rows=segments,section_definitions=definitions)
        if errors or pe: return None,list(dict.fromkeys(errors+pe))
        ids=[r['Tendon ID'] for r in system if r['Active']]
        return (points,ids,segments,definitions),list(dict.fromkeys(warnings+pw))
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as e:
        return blocked('Tendon geometry validation failed: '+str(e))

def render(state,spec):
    if spec.get('source_signature') != source_signature(state): return None
    prepared,_=prepare(state)
    if prepared is None: return None
    builder={'native_tendon_plan':_plan_figure,'native_tendon_elevation':_profile_figure}.get(spec.get('plot'))
    return builder(*prepared) if builder else None
