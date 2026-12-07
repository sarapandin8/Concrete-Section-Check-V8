"""Unfactored superimposed permanent loads; independent of CSI shell results."""
import math
DEFAULT=dict(ballast_gamma=20.,ballast_net_area_m2=0.,rail_line_kn_m=1.2,
             sleeper_line_kn_m=1.9,side_concrete_area_m2=.75,side_gamma=24.,
             side_width_m=1.35,centre_width_m=1.7,centre_kpa=0.,centre_confirmed=False,
             centre_mode='ballast',centre_ballast_depth_m=.45)
REFERENCE=('EN 1991-1-1:2002, Annex A, Table A.6: normal ballast 20 kN/m³; pair of UIC60 rails '
           '1.2 kN/m; timber sleepers including fastenings 1.9 kN/m at 600 mm spacing (excludes ballast allowance). '
           'Table A.1: normal-weight concrete 24 kN/m³, plus 1 kN/m³ for ordinary reinforcement. '
           'Side concrete unit weight is a project input. Verify actual materials and net ballast quantities.')
def config(raw):
    if raw is None:return None
    if not isinstance(raw,dict):raise ValueError('SDL inputs must be an object')
    out={}
    for k,v in DEFAULT.items():
        x=raw.get(k, 'manual' if k=='centre_mode' else v)
        if k=='centre_mode':
            if x not in ('ballast','manual'):raise ValueError('Invalid centre SDL method')
            out[k]=x; continue
        if isinstance(v,bool):
            if not isinstance(x,bool):raise ValueError('Invalid SDL input: '+k)
        else:
            if isinstance(x,bool):raise ValueError('Invalid SDL input: '+k)
            try:x=float(x)
            except (TypeError,ValueError):raise ValueError('Invalid SDL input: '+k) from None
            if not math.isfinite(x) or x<0 or (x==0 and k in ('ballast_gamma','side_gamma','side_width_m','centre_width_m')):
                raise ValueError('Invalid SDL input: '+k)
        out[k]=x
    return out

def derive(rail):
    s=config(rail.get('sdl'))
    if s is None:return None
    B=rail['width_m']
    fallback=s['ballast_net_area_m2']==0
    area=B*rail['ballast_mm']/1000 if fallback else s['ballast_net_area_m2']
    ballast=area*s['ballast_gamma']
    tracks=ballast+s['rail_line_kn_m']+s['sleeper_line_kn_m']
    side=s['side_concrete_area_m2']*s['side_gamma']
    centre_area=s['centre_width_m']*s['centre_ballast_depth_m']
    centre_q=s['centre_ballast_depth_m']*s['ballast_gamma'] if s['centre_mode']=='ballast' else (s['centre_kpa'] if s['centre_confirmed'] else None)
    out = {**s,'centre_ballast_area_m2':centre_area if s['centre_mode']=='ballast' else None,
            'centre_line':None if centre_q is None else centre_q*s['centre_width_m'],
            'layout_width_m':2*(B+s['side_width_m'])+s['centre_width_m'],
            'ballast_area_used':area,'ballast_assumed':fallback,'ballast_line':ballast,
            'track_sdl_line':tracks,'track_sdl_kpa':tracks/B,'side_line':side,
            'side_sdl_kpa':side/s['side_width_m'],'centre_sdl_kpa':centre_q,
            'track_width_m':B,'track_ballast_depth_m':rail['ballast_mm']/1000,'train_kpa':rail['applied_kpa']}
    if rail.get('layout'):
        from .railway_geometry147 import widths
        ws=widths(rail['layout'])
        out.update(layout=rail['layout'], layout_width_m=rail['layout']['deck_width_m'],
                   centre_width_m=ws[2], centre_ballast_area_m2=ws[2]*s['centre_ballast_depth_m'] if s['centre_mode']=='ballast' else None,
                   centre_line=None if centre_q is None else centre_q*ws[2])
        bands=[]
        for i,(name,w) in enumerate(zip(('Outer side 1','Track 1','Central strip','Track 2','Outer side 2'),ws)):
            if i in (1,3):
                t=rail['tracks'][0 if i==1 else 1]
                a=w*rail['ballast_mm']/1000 if fallback else s['ballast_net_area_m2']
                bl=a*s['ballast_gamma']; line=bl+s['rail_line_kn_m']+s['sleeper_line_kn_m']
                bands.append(dict(name=name,width=w,q=line/w,ll=t['applied_kpa'],line=line,area=a,ballast_line=bl))
            elif i==2:
                bands.append(dict(name=name,width=w,q=centre_q,ll=0.,line=out['centre_line']))
            else:
                bands.append(dict(name=name,width=w,q=side/w,ll=0.,line=side))
        out['bands']=bands
        out['length_m']=rail['length_m']
        out['total_sdl_kn']=None if any(b['line'] is None for b in bands) else sum(b['line'] for b in bands)*rail['length_m']
    return out


def zones(sd):
    """Two physical track strips, whether one or both are loaded in a case."""
    if sd.get('bands'):
        return [(b['name'],b['width'],b['q'],b['ll']) for b in sd['bands']]
    return [('Outer side (each)',sd['side_width_m'],sd['side_sdl_kpa'],0.),
            ('Track strip (each)',sd['track_width_m'],sd['track_sdl_kpa'],sd['train_kpa']),
            ('Central strip',sd['centre_width_m'],sd['centre_sdl_kpa'],0.)]

def trace(sd):
    """Shared substitution lines for UI and Word; unfactored values."""
    a=sd
    items=[
        ('Track — ballast area', (f"A = {a['track_width_m']:g} × {a['track_ballast_depth_m']:g} = {a['ballast_area_used']:.3f} m² per track (trial rectangle)" if a['ballast_assumed'] else f"A = {a['ballast_area_used']:.3f} m² per track (entered net area)")),
        ('Track — ballast weight', f"w = {a['ballast_area_used']:.3f} × {a['ballast_gamma']:g} = {a['ballast_line']:.2f} kN/m"),
        ('Track — total SDL', f"q = ({a['ballast_line']:.2f} + {a['rail_line_kn_m']:g} rails + {a['sleeper_line_kn_m']:g} sleepers/fastenings) / {a['track_width_m']:g} = {a['track_sdl_kpa']:.2f} kN/m²"),
        ('Outer side — barrier + walkway', f"w = {a['side_concrete_area_m2']:g} × {a['side_gamma']:g} = {a['side_line']:.2f} kN/m per side"),
        ('Outer side — SDL', f"q = {a['side_line']:.2f} / {a['side_width_m']:g} = {a['side_sdl_kpa']:.2f} kN/m²")]
    if a.get('bands'):
        items=[]
        for b in a['bands']:
            name,w=b['name'],b['width']
            if name.startswith('Track'):
                area_eq=f"{w:g} × {a['track_ballast_depth_m']:g} = " if a['ballast_assumed'] else 'entered net area = '
                items += [(name+' — ballast section',f"A = {area_eq}{b['area']:.3f} m²"),
                          (name+' — SDL',f"q = ({b['area']:.3f} × {a['ballast_gamma']:g} + {a['rail_line_kn_m']:g} + {a['sleeper_line_kn_m']:g}) / {w:g} = {b['q']:.2f} kN/m²")]
            elif name.startswith('Outer'):
                items.append((name+' — SDL',f"q = {a['side_concrete_area_m2']:g} × {a['side_gamma']:g} / {w:g} = {b['q']:.2f} kN/m²"))
    if a['centre_mode']=='ballast':
        items.extend([
            ('Central — ballast section', f"A = {a['centre_width_m']:g} × {a['centre_ballast_depth_m']:g} = {a['centre_ballast_area_m2']:.3f} m²"),
            ('Central — ballast weight', f"w = {a['centre_ballast_area_m2']:.3f} × {a['ballast_gamma']:g} = {a['centre_line']:.2f} kN/m"),
            ('Central — SDL', f"q = {a['centre_ballast_depth_m']:g} × {a['ballast_gamma']:g} = {a['centre_sdl_kpa']:.2f} kN/m²")])
    else:
        items.append(('Central — SDL', 'Not recorded' if a['centre_sdl_kpa'] is None else f"User-entered manual q = {a['centre_sdl_kpa']:.2f} kN/m²"))
    return items
