"""Symmetric, column-aligned pretensioned strand layout. Geometry only, no design approval."""
import math
from shapely.geometry import Point
from .igird_auxrebar113 import polygon


def generate(geometry, *, first_count, rows, pitch_x, pitch_y, side_cover, bottom_cover, diameter, minimum_spacing, minimum_edge_cl=0.):
    vals=[float(v) for v in (pitch_x,pitch_y,side_cover,bottom_cover,diameter,minimum_spacing,minimum_edge_cl)]
    if not all(math.isfinite(v) and v>=0 for v in vals) or diameter<=0 or minimum_spacing<=0:
        raise ValueError('Invalid grid dimensions.')
    if not 1<=first_count<=100 or first_count!=int(first_count) or not 1<=rows<=50 or rows!=int(rows):
        raise ValueError('Use 1–100 strands in first row and 1–50 rows.')
    if min(pitch_x,pitch_y)<minimum_spacing:raise ValueError('Grid pitch is below configured practical minimum spacing.')
    p=polygon(geometry);ymin=p.bounds[1];r=diameter/2
    if abs(p.bounds[0]+p.bounds[2])>1e-6:raise ValueError('Symmetric, centered I-girder geometry required.')
    # True perpendicular clearance incl. haunches and holes, not just horizontal width.
    clear=max(side_cover+r, minimum_edge_cl)
    y0=ymin+max(bottom_cover+r, minimum_edge_cl)
    master=[(i-(first_count-1)/2)*pitch_x for i in range(int(first_count))]
    if y0-ymin<clear-1e-8:raise ValueError('Bottom row cannot meet the selected boundary clearance; increase bottom cover.')
    result=[]
    for j in range(int(rows)):
        y=y0+j*pitch_y
        def fits(x):
            q=Point(x,y)
            return p.covers(q) and p.boundary.distance(q)>=clear-1e-7
        xs=[x for x in master if fits(x) and fits(-x)]
        if j==0 and len(xs)!=first_count:raise ValueError('First row does not fit: reduce count/pitch or review cover and geometry.')
        if not xs:raise ValueError(f'Row {j+1} has no aligned positions within cover. Reduce number of rows or review grid.')
        result.append({'row':j+1,'y_mm':y-ymin,'xs':xs,'clear_mm':min(p.boundary.distance(Point(x,y))-r for x in xs)})
    return result


def mark_review(state):
    from .igird_loss_span110 import KEY,span,clear_runtime
    state[KEY]={'pending':True,'span_m':span(state),'reason':'strand layout change'}
    clear_runtime(state)
