"""Explicit constant-width, two-track layout measured from one deck edge."""
import math

def config(raw):
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError('Girder layout must be an input object')
    try:
        deck=float(raw['deck_width_m'])
        pos=raw['girder_cl_m']
        if isinstance(pos,str):
            pos=pos.replace(';',',').split(',')
        pos=[float(x) for x in pos]
        split=float(raw['split_after'])
        single=int(raw.get('single_track',1))
    except (ValueError,TypeError,KeyError,OverflowError):
        raise ValueError('Enter deck width, ordered girder C/L offsets and track split') from None
    if not math.isfinite(deck) or not 4<=len(pos)<=100 or not all(math.isfinite(x) for x in pos):
        raise ValueError('Enter 4–100 finite girder C/L offsets and a finite deck width')
    if not 0<pos[0] or not pos[-1]<deck or any(b-a<.001 for a,b in zip(pos,pos[1:])):
        raise ValueError('Girder C/L offsets must increase from one deck edge, inside the deck')
    if not math.isfinite(split) or split!=int(split) or not 2<=split<=len(pos)-2 or single not in (1,2):
        raise ValueError('Assign at least two girders to each of the two disjoint track strips')
    return dict(deck_width_m=deck,girder_cl_m=pos,split_after=int(split),single_track=single)

def widths(g):
    p=g['girder_cl_m']; k=g['split_after']
    return [p[0],p[k-1]-p[0],p[k]-p[k-1],p[-1]-p[k],g['deck_width_m']-p[-1]]

def tracks(g):
    w=widths(g); k=g['split_after']; n=len(g['girder_cl_m'])
    return [(1,w[1],f'G1–G{k}'),(2,w[3],f'G{k+1}–G{n}')]
