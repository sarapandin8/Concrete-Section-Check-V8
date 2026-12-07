"""Explicit U20 force-equivalent static strip load; metadata only, never shell-force scaling."""
from __future__ import annotations
import math

DEFAULT = dict(length_m=25., slab_mm=300., sleeper_length_mm=2000.,
               sleeper_width_mm=272., sleeper_spacing_mm=600., gauge_mm=1000.,
               axle_kn=200., axle_count=4, axle_spacing_m=1.6, end_gap_m=.8,
               line_kn_m=64., dynamic_factor=1.24, uls_factor=1.5, track_count=2)
REFERENCE = ('EN 1991-2:2003, 6.3.6.1–6.3.6.3, Figs. 6.4–6.6 (rail/sleeper/ballast distribution); '
             '6.3.2 and Fig. 6.1 (load-model arrangement); 6.4.5 (dynamic effects). '
             'U20 magnitudes, dynamic factor and ULS factor are project inputs, not prescribed here by EN 1991-2.')
SCOPE = ('Full-length UDL conserves total vertical force for the specified fully contained axle group and blank zones only; '
         'it is not an envelope of U20 effects. Check actual axle positions, local flexure, one-way shear, punching, '
         'track loading patterns, eccentricity and project dynamic factors separately. Imported CSI actions are unchanged. '
         'No verification of the area-load assignment or combination factors is possible from the shell forces alone.')

def config(raw):
    if raw is None:
        return None
    if not isinstance(raw,dict):
        raise ValueError('Railway load derivation requires an input object')
    out={}
    for k,v in DEFAULT.items():
        try:
            x=float(raw.get(k,v))
        except (ValueError,TypeError):
            raise ValueError('Invalid U20 input: '+k) from None
        if isinstance(raw.get(k),bool) or not math.isfinite(x) or x<0 or (x==0 and k!='end_gap_m'):
            raise ValueError('Invalid U20 input: '+k)
        if k in ('axle_count','track_count'):
            if x!=int(x) or x>100: raise ValueError('Positive integer required: '+k)
            x=int(x)
        out[k]=x
    if out['dynamic_factor']<1: raise ValueError('Dynamic factor must be at least 1.0')
    if out['gauge_mm']>=out['sleeper_length_mm']: raise ValueError('Gauge must be smaller than sleeper length')
    if (out['axle_count']-1)*out['axle_spacing_m']+2*out['end_gap_m']>out['length_m']:
        raise ValueError('Full axle group including end gaps does not fit in the loaded length')
    from .railway_sdl145 import config as sdl_config
    out['sdl'] = sdl_config(raw.get('sdl'))
    from .railway_geometry147 import config as layout_config
    out['layout'] = layout_config(raw.get('layout'))
    if out['layout'] and out['track_count'] not in (1,2):
        raise ValueError('Two-track layout requires one or two loaded tracks')
    return out

def derive(basis):
    p=config(basis.get('railway_udl'))
    if p is None or basis.get('method')!='equivalent_udl': return None
    width=float(basis['track_width_m']); applied=float(basis['nominal_pressure_kpa']); ballast=float(basis['ballast_mm'])
    if not all(math.isfinite(x) for x in (width,applied,ballast)) or width<=0 or applied<=0 or ballast<0:
        raise ValueError('Invalid strip width, applied pressure or ballast depth')
    L=p['length_m']; blank=(p['axle_count']-1)*p['axle_spacing_m']+2*p['end_gap_m']
    ax=p['axle_kn']*p['axle_count']; udl=p['line_kn_m']*(L-blank)
    static=ax+udl; dynamic=static*p['dynamic_factor']; area=L*width
    spread=ballast/4
    B=(p['sleeper_length_mm']+2*spread)/1000; b=(p['sleeper_width_mm']+2*spread)/1000
    q=dynamic/area
    track_results=[]
    if p['layout']:
        from .railway_geometry147 import tracks
        for i,w,label in tracks(p['layout']):
            loaded=p['track_count']==2 or p['layout']['single_track']==i
            a=L*w
            track_results.append(dict(track=i,label=label,width_m=w,area_m2=a,
                q_eq=dynamic/a,q_static=static/a,loaded=loaded,
                applied_kpa=applied if loaded else 0.,applied_kn=applied*a if loaded else 0.,
                ratio=applied*a/dynamic if loaded else None))
        # Compatibility scalar is governing loaded track, never an average.
        gov=max((t for t in track_results if t['loaded']),key=lambda t:t['q_eq'])
        width,area,q=gov['width_m'],gov['area_m2'],gov['q_eq']
    return {**p,'width_m':width,'applied_kpa':applied,'ballast_mm':ballast,'blank_m':blank,
            'axles_kn':ax,'line_total_kn':udl,'static_kn':static,'dynamic_kn':dynamic,'area_m2':area,
            'q_static':static/area,'q_eq':q,'q_applied_uls':applied*p['uls_factor'],
            'applied_kn':applied*area,'ratio':applied/q,'physical_width_m':B,'physical_length_m':b,
            'physical_area_m2':B*b,'physical_average_kpa':dynamic/(L*B),'q_reference_3_3':dynamic/(L*3.3),
            'tracks':track_results, 'total_applied_kn':sum(t['applied_kn'] for t in track_results) if track_results else applied*area*p['track_count']}

def rows(d):
    return [('Loaded length, L (m)',f"{d['length_m']:g}"),('Deck thickness (mm)',f"{d['slab_mm']:g}"),
        ('Sleeper length × width (mm)',f"{d['sleeper_length_mm']:g} × {d['sleeper_width_mm']:g}"),
        ('Sleeper spacing / track gauge (mm)',f"{d['sleeper_spacing_mm']:g} / {d['gauge_mm']:g}"),
        ('Ballast under sleeper (mm)',f"{d['ballast_mm']:g}"),
        ('Axles / axle force (kN)',f"{d['axle_count']} / {d['axle_kn']:g}"),
        ('Axle spacing / end gap (m)',f"{d['axle_spacing_m']:g} / {d['end_gap_m']:g}"),
        ('U20 line UDL (kN/m)',f"{d['line_kn_m']:g}"),
        ('Dynamic / ULS factor (project input)',f"{d['dynamic_factor']:g} / {d['uls_factor']:g}"),
        ('Loaded tracks',str(d['track_count'])),
        ('Equivalent CSI strip width C/L–C/L (m)', ', '.join(f"T{t['track']}: {t['width_m']:.3f}" for t in d['tracks']) if d['tracks'] else f"{d['width_m']:.3f}"),
        ('Recorded CSI pressure incl. dynamic (kN/m²)',f"{d['applied_kpa']:.2f}")]
