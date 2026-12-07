"""Shared, parameter-driven SDL zoning sketch for Streamlit and Word."""
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

def diagram(sd):
    im=Image.new('RGB',(1600,590),'white')
    g=ImageDraw.Draw(im)
    ink='#22374c'
    def txt(x,y,t,size=26,fill=ink):
        g.text((x,y),t,font=ImageFont.load_default(size=size),fill=fill,anchor='mm')
    def rect(x0,y0,x1,y1,color):
        g.rectangle((x0,y0,x1,y1),fill=color,outline='#526779',width=2)
    side,track,center=sd['side_width_m'],sd['track_width_m'],sd['centre_width_m']
    widths=[side,track,center,track,side]
    values=[sd['side_sdl_kpa'],sd['track_sdl_kpa'],sd['centre_sdl_kpa'],sd['track_sdl_kpa'],sd['side_sdl_kpa']]
    if sd.get('bands'):
        widths=[b['width'] for b in sd['bands']]; values=[b['q'] for b in sd['bands']]
    colors=['#f2c991','#9cc8eb','#a9d6b8','#9cc8eb','#f2c991']
    names=['Outer side','Track 1','Central','Track 2','Outer side']
    x=[75.]
    for w in widths:x.append(x[-1]+1450*w/sum(widths))
    txt(800,28,'Superimposed dead load - transverse zone assignment',36)
    txt(800,75,'Unfactored pressures (kN/m2) | two-track layout | strips extend along the loaded length',25)
    rect(75,330,1525,370,'#aebdca')
    for i,(a,b) in enumerate(zip(x,x[1:])):
        rect(a,260,b,330,colors[i])
        mid=(a+b)/2
        # Numbered zone markers avoid overflowing very narrow strips.
        txt(mid,295,str(i+1),24)
        for j in range(3):
            xx=a+(b-a)*(j+1)/4
            g.line((xx,208,xx,252),fill='#3a566f',width=3)
            g.polygon([(xx-6,243),(xx+6,243),(xx,255)],fill='#3a566f')
    girder_x=x[1:-1] if not sd.get('layout') else [75+1450*p/sd['layout_width_m'] for p in sd['layout']['girder_cl_m']]
    half=min(27., min((b-a for a,b in zip(girder_x,girder_x[1:])),default=54.)*.37)
    for n,xx in enumerate(girder_x,1):
        rect(xx-half,370,xx+half,383,'#8799ad')
        rect(xx-half*.25,383,xx+half*.25,412,'#8799ad')
        rect(xx-half*.7,412,xx+half*.7,422,'#8799ad')
        if sd.get('layout') and half>=12:txt(xx,432,f'G{n}',17)
    for xx in x[1:-1]:g.line((xx,252,xx,370),fill='#526779',width=2)
    txt(800,461,f"Total width = {sd['layout_width_m']:.2f} m; boundaries at outer/inner girder C/L",25)
    # Fixed-width legend remains readable even for arbitrarily narrow zones.
    for i,(name,w,q,color) in enumerate(zip(names,widths,values,colors)):
        a=80+i*290; b=a+280
        rect(a,107,b,191,color)
        txt((a+b)/2,127,f'{i+1}  {name}',25)
        txt((a+b)/2,155,'Not recorded' if q is None else f'{q:.2f} kN/m2',25)
        txt((a+b)/2,179,f'{w:.2f} m',22)
    center_note=(f"Central ballast: {sd['centre_ballast_depth_m']:.3f} m x {sd['ballast_gamma']:g} kN/m3" if sd['centre_mode']=='ballast' else 'Central SDL: manual / legacy input')
    txt(800,494,center_note,28)
    ll_note=(f"Train LL (separate pattern): T1 {sd['bands'][1]['ll']:.2f}; T2 {sd['bands'][3]['ll']:.2f} kN/m2" if sd.get('bands') else f"Train LL: {sd['train_kpa']:.2f} kN/m2 on each loaded track only; separate load pattern.")
    txt(800,534,ll_note,25)
    txt(800,571,(f"{len(sd['layout']['girder_cl_m'])} girder C/L positions shown; SDL bands are load zones, not physical components." if sd.get('layout') else 'Schematic: intermediate girders omitted; SDL bands are load zones, not physical component geometry.'),21)
    out=BytesIO();im.save(out,format='PNG');return out.getvalue()
