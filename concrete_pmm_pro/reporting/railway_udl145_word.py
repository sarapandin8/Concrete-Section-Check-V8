"""Compact load-basis Word section and original engineering sketches."""
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from . import bg40_template as ref
from concrete_pmm_pro.analysis.railway_udl145 import derive, rows, REFERENCE, SCOPE

def diagram(d):
    im=Image.new('RGB',(1500,790),'white'); g=ImageDraw.Draw(im)
    def font(size,bold=False):
        return ImageFont.load_default(size=size)
    def text(x,y,t,size=25,color='#24374a',anchor='mm'):
        g.text((x,y),str(t),font=font(size),fill=color,anchor=anchor)
    def rect(x0,y0,x1,y1,fill,outline='#475569'):
        g.rectangle((x0,y0,x1,y1),fill=fill,outline=outline,width=2)
    def dim(x0,x1,y,t):
        g.line((x0,y,x1,y),fill='#24374a',width=2)
        for x in (x0,x1):g.line((x,y-11,x,y+11),fill='#24374a',width=2)
        text((x0+x1)/2,y+20,t,23)
    def arrow(x,y0,y1):
        g.line((x,y0,x,y1-9),fill='#b91c1c',width=3)
        g.polygon([(x-7,y1-12),(x+7,y1-12),(x,y1)],fill='#b91c1c')
    # Separate transverse and longitudinal cuts. Fit dimensions independently.
    text(375,24,'A. Transverse section',30);text(1125,24,'B. Longitudinal section',30)
    g.line((750,8,750,432),fill='#d5dbe4',width=2)
    for panel in (0,1):
        cx=375+750*panel
        half=220 if panel==0 else 62
        width=d['sleeper_length_mm'] if panel==0 else d['sleeper_width_mm']
        eff=d['physical_width_m'] if panel==0 else d['physical_length_m']
        spread=half*(eff*1000/width-1)
        scale=min(1.,310/(half+spread))
        half*=scale;spread*=scale
        centres=[cx] if panel==0 else [cx-198,cx,cx+198]
        rect(cx-340,245,cx+340,290,'#aebdca')
        for c in centres:
            g.polygon([(c-half,145),(c+half,145),(c+half+spread,245),(c-half-spread,245)],fill='#dbe4ed',outline='#4176a7')
            rect(c-half,115,c+half,145,'#a78a6a')
        if panel==0:
            rail_half=half*d['gauge_mm']/d['sleeper_length_mm']
            for x in (cx-rail_half,cx+rail_half):
                rect(x-16,88,x+16,115,'#53657a');arrow(x,50,85)
            text(cx,66,f"Gauge {d['gauge_mm']:g} mm",22)
        else:
            g.line((cx-310,105,cx+310,105),fill='#53657a',width=9)
            for i,c in enumerate(centres):
                arrow(c,65,105);text(c,52,['25%','50%','25%'][i],20)
            text(cx,172,f"Spacing {d['sleeper_spacing_mm']:g} mm",21)
        text(cx,129,f"Sleeper {width:g} mm" if panel==0 else f"{width:g} mm",19,'#ffffff')
        text(cx,210,f"Ballast {d['ballast_mm']:g} mm; 4V:1H",22)
        text(cx,266,f"Deck slab {d['slab_mm']:g} mm",22)
        dim(cx-half-spread,cx+half+spread,326,f"Effective {eff*1000:,.0f} mm")
    # Layout sketch: loaded strip selected explicitly by girder centrelines.
    text(750,405,'C. Full-length equivalent UDL - one track strip',30)
    left,right=245,1255
    rect(85,530,1415,580,'#aebdca')
    centres=(left,left+(right-left)/3,left+2*(right-left)/3,right)
    if d.get('layout'):
        layout=d['layout']; gov=max((t for t in d['tracks'] if t['loaded']),key=lambda t:t['q_eq'])
        pos=layout['girder_cl_m']; k=layout['split_after']; seg=pos[:k] if gov['track']==1 else pos[k:]
        centres=[left+(right-left)*(p-seg[0])/(seg[-1]-seg[0]) for p in seg]
    half=min(75.,min(b-a for a,b in zip(centres,centres[1:]))*.36)
    for c in centres:
        rect(c-half,580,c+half,603,'#8fa2b6');rect(c-half*.3,603,c+half*.3,665,'#8fa2b6');rect(c-half*.76,665,c+half*.76,685,'#8fa2b6')
    rect(left,501,right,530,'#92bdf1','#3974b9')
    for x in range(left+16,right,49):arrow(x,463,500)
    text(750,445,f"Recorded pressure {d['applied_kpa']:.2f} kN/m2",26)
    for c in (left,right):
        for y in range(548,711,14):g.line((c,y,c,y+7),fill='#475569',width=2)
    dim(left,right,714,f"B_eq = {d['width_m']:.3f} m  |  girder C/L to girder C/L")
    text(750,775,('Governing loaded track shown; full cross-section in SDL diagram.' if d.get('layout') else 'Schematic, not to scale; girder count/spacing illustrated only. Actual CSI assignment must match recorded width.'),20)
    out=BytesIO();im.save(out,format='PNG');return out.getvalue()

def append_section(doc,basis,*,include_figures=True,drawing_id=None,heading='Railway loading — equivalent static UDL'):
    d=derive(basis or {})
    if d is None:return False
    h=ref.heading(doc,heading,2);h.paragraph_format.page_break_before=False
    def para(t,bold=False):
        p=ref.paragraph_format(doc.add_paragraph(t),'body')
        p.paragraph_format.space_after=Pt(1);p.paragraph_format.space_before=Pt(0)
        for r in p.runs:r.font.size=Pt(10);r.bold=bold
        return p
    para('REVIEW — project load idealization, not a code-derived replacement of local axle effects.',True)
    para(REFERENCE)
    t=doc.add_table(rows=1,cols=2);ref.table_properties(t)
    for c,v in zip(t.rows[0].cells,('Design parameter','Value')):c.text=v;ref.cell_format(c,True)
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
    for a,b in rows(d):
        cells=t.add_row().cells
        for c,v in zip(cells,(a,b)):
            c.text=v;ref.cell_format(c)
            for p in c.paragraphs:
                p.paragraph_format.space_after=Pt(1);p.paragraph_format.space_before=Pt(1)
                for r in p.runs:r.font.size=Pt(9)
        t.rows[-1]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
    if d.get('layout'):
        g=d['layout']
        para(f"Deck width = {g['deck_width_m']:g} m; {len(g['girder_cl_m'])} girders. C/L offsets from one edge (m): "+', '.join(f'{v:g}' for v in g['girder_cl_m'])+'.')
    if include_figures:
        p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.keep_with_next=True;p.paragraph_format.line_spacing=1.0;p.paragraph_format.space_before=Pt(5);p.paragraph_format.space_after=Pt(2)
        pic=p.add_run().add_picture(BytesIO(diagram(d)),width=Cm(13.5))
        if drawing_id:pic._inline.docPr.id=drawing_id()
        pic._inline.docPr.set('descr','Railway loading: transverse and longitudinal ballast spread and full-length equivalent strip')
        para('Railway load transfer and CSI area-load strip (schematic). Physical ballast spread and equivalent strip are distinct.')
    calc_head=ref.heading(doc,'Load calculation and substitution',3)
    calc_head.paragraph_format.keep_with_next=True
    para('Ballast dispersion (4V:1H, no cant, full sleeper support assumed):')
    para(f"B_phys = ({d['sleeper_length_mm']:g} + 2 × {d['ballast_mm']:g}/4)/1000 = {d['physical_width_m']:.3f} m")
    para(f"b_phys = ({d['sleeper_width_mm']:g} + 2 × {d['ballast_mm']:g}/4)/1000 = {d['physical_length_m']:.3f} m")
    para(f"A_phys = B_phys × b_phys = {d['physical_area_m2']:.4f} m² per sleeper")
    para('Full axle group contained within the loaded length; UDL absent from group and end gaps:').paragraph_format.keep_with_next=True
    para(f"l_group = ({d['axle_count']} − 1) × {d['axle_spacing_m']:g} + 2 × {d['end_gap_m']:g} = {d['blank_m']:.3f} m")
    para(f"P_static = {d['axle_count']} × {d['axle_kn']:g} + {d['line_kn_m']:g} × ({d['length_m']:g} − {d['blank_m']:g}) = {d['static_kn']:,.2f} kN")
    para(f"P_dyn = {d['static_kn']:,.2f} × {d['dynamic_factor']:g} = {d['dynamic_kn']:,.2f} kN per track")
    if d.get('tracks'):
        for t in d['tracks']:
            para(f"Track {t['track']} ({t['label']}): A_eq = {d['length_m']:g} × {t['width_m']:g} = {t['area_m2']:,.2f} m²; q_eq = {d['dynamic_kn']:,.2f} / {t['area_m2']:,.2f} = {t['q_eq']:.2f} kN/m²",True)
            if t['loaded']:
                para(f"Entered CSI q = {t['applied_kpa']:.2f} kN/m²; ratio = {t['ratio']:.3f}; applied resultant = {t['applied_kn']:,.2f} kN.")
            else:para('Not loaded in this case (SDL remains present).')
        para(f"Total applied train LL = {d['total_applied_kn']:,.2f} kN for {d['track_count']} loaded track(s).")
    else:
        para(f"A_eq = L × B_eq = {d['length_m']:g} × {d['width_m']:g} = {d['area_m2']:,.2f} m²")
        para(f"q_eq = P_dyn / A_eq = {d['dynamic_kn']:,.2f} / {d['area_m2']:,.2f} = {d['q_eq']:.2f} kN/m²",True)
        para(f"Reference comparison at B_eq = 3.30 m (same force and length): q_eq = {d['q_reference_3_3']:.2f} kN/m². "
             'For the original 25 m case, 29.92 rounds to 30 kN/m². Recalculate for other spans or widths.')
        para(f"Recorded CSI q = {d['applied_kpa']:.2f} kN/m²; applied / equivalent = {d['ratio']:.3f}; applied resultant = {d['applied_kn']:,.2f} kN per track; "
             f"all {d['track_count']} tracks = {d['total_applied_kn']:,.2f} kN.")
    para(f"ULS example: q_u = {d['uls_factor']:g} × {d['applied_kpa']:.2f} = {d['q_applied_uls']:.2f} kN/m². Dynamic factor is included once in the nominal equivalent pressure.")
    if d['ratio']<.999:para('REVIEW: recorded pressure is less than the force-equivalent pressure for the entered case.',True)
    para(SCOPE)
    from concrete_pmm_pro.analysis import railway_sdl145 as sdl
    sd=sdl.derive(d)
    if sd:
        ref.heading(doc,'Superimposed dead load (SDL) schedule',3)
        para(sdl.REFERENCE)
        para('Unfactored SDL; add train LL separately. Equal component quantities on both tracks/sides assumed unless rectangular trial areas vary with width.')
        if include_figures:
            from .railway_sdl146_figure import diagram as sdl_diagram
            p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.keep_with_next=True
            p.paragraph_format.space_after=Pt(2);p.paragraph_format.line_spacing=1.0
            pic=p.add_run().add_picture(BytesIO(sdl_diagram(sd)),width=Cm(14))
            if drawing_id:pic._inline.docPr.id=drawing_id()
            pic._inline.docPr.set('descr','SDL transverse assignment: outer sides, two track strips and central ballast zone')
            para('SDL zone assignment (schematic; recorded widths and pressures).')
        for label,equation in sdl.trace(sd):
            para(f"{label}: {equation}")
        tt=doc.add_table(rows=1,cols=4);ref.table_properties(tt)
        for c,v in zip(tt.rows[0].cells,('Zone','Width (m)','SDL (kN/m²)','Train LL (kN/m²)')):c.text=v;ref.cell_format(c,True)
        tt.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
        for name,w,q,ll in sdl.zones(sd):
            vals=(name,f"{w:.2f}",'Not recorded' if q is None else f"{q:.2f}",f"{ll:.2f}")
            rr=tt.add_row();rr._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
            for c,v in zip(rr.cells,vals):
                c.text=v;ref.cell_format(c)
                for pp in c.paragraphs:
                    pp.paragraph_format.keep_with_next=True
                    pp.paragraph_format.space_after=Pt(1);pp.paragraph_format.space_before=Pt(1)
                    for run in pp.runs:run.font.size=Pt(9)
        for c in tt.rows[-1].cells:
            for pp in c.paragraphs:pp.paragraph_format.keep_with_next=False
        if sd.get('bands') and sd['total_sdl_kn'] is not None:
            para(f"Full-length SDL resultant = {sd['total_sdl_kn']:,.2f} kN over {sd['length_m']:g} m (all five zones).")
        para('Keep self-weight in DEAD and actual OCS loads in SDL_OCS. Verify net ballast, other installations and waterproofing; use actual barrier line/patch loads for local checks. No CSI force rescaling.')
        if d['sleeper_spacing_mm']!=600:para('Review sleeper line weight for the actual spacing; the code example is at 600 mm.')
    return True
