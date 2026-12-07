"""Read-only Deck Slab design review supplement (not a design certificate).
Only stored Analysis results. No solver call, new resistance credit, or project writes.
"""
from __future__ import annotations
from io import BytesIO
from types import SimpleNamespace
import math
import re
from numbers import Real
import pandas as pd
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from . import bg40_template as ref
from .figure_export import static_image_export_session, plotly_figure_to_png_bytes
from .bg40_word import _equation
from concrete_pmm_pro.analysis.slab_shell56 import GROUPS
from concrete_pmm_pro.analysis.slab_integrated122 import VERSION as INTEGRATED, SCOPE
from concrete_pmm_pro.analysis.slab_connections59 import INCLUDED

VERSION='SLAB.RELEASE145'
KEY='slab_shell55_integrated122_runtime_study'
ARTIFACT='slab_shell55_report123_artifact'


def current(state):
    from concrete_pmm_pro.analysis.slab_review68 import current as current_result
    r=current_result(state)
    saved=state.get(KEY)
    if not r or not isinstance(saved,dict):return None
    sig=saved.get('signature',())
    if not isinstance(sig,(tuple,list)) or len(sig) not in (8,9):return None
    if sig[:2]!=(INTEGRATED,r['fingerprint']) or not isinstance(sig[2],str) or not re.fullmatch('[0-9a-f]{64}',sig[2]) or sig[4] is not True:return None
    study=saved.get('study',{})
    if study.get('version')!=INTEGRATED or study.get('source_fingerprint')!=r['fingerprint'] or study.get('target')!=sig[5] or not study.get('trials'):return None
    if study.get('construction')!=(sig[8] if len(sig)==9 else None):return None
    baseline=next((t for t in study['trials'] if t['trial']==0),None)
    if not baseline or not baseline.get('uls') or baseline['uls'].get('stored_field') is None:return None
    if saved.get('zone') is not None:
        z=state.get('slab_shell55_optimize119_runtime_study',{})
        if z.get('signature')!=sig[6]:return None
        if tuple((v['start'],v['end'],tuple(v['steel'].spacing)) for v in z.get('study',{}).get('zones',[]))!=sig[7]:return None
    # Bound to the last explicitly calculated Service file, not a future upload.
    return r,saved


def artifact_signature(result,saved,project):
    """Hash the actual report evidence, not the identity of a runtime object."""
    from .source_digest import source_digest
    return source_digest((VERSION,project,saved,result.get('load_basis'),result['steel'],result['rows'],result['geometry'].elements,result.get('connections',{})))


def fmt(x,n=3):
    if x is None or pd.isna(x):return 'Unavailable'
    if isinstance(x,Real):
        if math.isinf(x):return 'Infinite' if x>0 else '-Infinite'
        return f'{x:,.{n}f}'
    return str(x)


def para(doc,text,role='body',bold=False):
    p=doc.add_paragraph(str(text));ref.paragraph_format(p,role)
    p.paragraph_format.space_after=Pt(4);p.paragraph_format.space_before=Pt(0)
    p.paragraph_format.line_spacing=1.08
    for r in p.runs:
        r.font.size=Pt(10);r.bold=bold
    return p


def head(doc,text,level=1):
    p=ref.heading(doc,text,level);p.paragraph_format.space_before=Pt(7);p.paragraph_format.space_after=Pt(5)
    for r in p.runs:r.font.size=Pt(15 if level==1 else 12)
    return p


def table(doc,headers,rows):
    t=doc.add_table(rows=1,cols=len(headers));ref.table_properties(t);t.autofit=True
    for i,v in enumerate(headers):t.rows[0].cells[i].text=str(v);ref.cell_format(t.rows[0].cells[i],True)
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
    for row in rows:
        cells=t.add_row().cells
        for i,v in enumerate(row):cells[i].text=str(v);ref.cell_format(cells[i])
    for row in t.rows:
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for cell in row.cells:
            for p in cell.paragraphs:
                p.paragraph_format.space_after=Pt(2);p.paragraph_format.space_before=Pt(2);p.paragraph_format.line_spacing=1.0
                for run in p.runs:run.font.size=Pt(9)
    # Avoid joining adjacent tables in Word.
    spacer=doc.add_paragraph();spacer.paragraph_format.space_after=Pt(0);spacer.paragraph_format.space_before=Pt(0);spacer.paragraph_format.line_spacing=Pt(3)
    return t


def ident(g):
    return ' / '.join(str(g.get(k,'—')) for k in ('AreaElem','Joint','OutputCase','StepType','StepNum'))


def build(result,saved,*,project='Project not recorded',renderer=None):
    """Generate Word bytes from a validated current runtime study.
    renderer injection is for QA only; normal path uses bounded shared Kaleido.
    """
    from concrete_pmm_pro.visualization.slab_smooth116 import steel_figures
    from concrete_pmm_pro.visualization.slab_shell56 import ALL_CASES
    from concrete_pmm_pro.visualization.slab_visual117 import section_figure
    from concrete_pmm_pro.visualization.slab_detail120 import figure as detail_figure
    sig=saved['signature'];study=saved['study'];base=next(x for x in study['trials'] if x['trial']==0)
    if len(sig) not in (8,9) or sig[:2]!=(INTEGRATED,result['fingerprint']) or study['version']!=INTEGRATED or study.get('source_fingerprint')!=result['fingerprint'] or study['target']!=sig[5] or study.get('construction')!=(sig[8] if len(sig)==9 else None):raise ValueError('Stale integrated evidence')
    if base['uls'] is None or not base['sls_governor']:raise ValueError('Current layout needs both stored ULS and Service evidence.')
    steel=result['steel'];src=result['rows'];stored=base['uls'].get('stored_field')
    if stored is None:raise ValueError('Stored current-layout N–M field missing. Recalculate integrated alternatives in Analysis.')
    if not src.index.is_unique or not stored.index.is_unique or set(stored.index)!=set(src.loc[src[INCLUDED]].index):
        raise ValueError('Stored field and current retained source identities differ')
    for k in ('area','diameter','spacing','centre','fy'):
        if list(getattr(base['steel'],k))!=list(getattr(steel,k)):raise ValueError('Stored baseline and current layout do not match')
    if base['steel'].fc!=steel.fc:raise ValueError('Stored concrete material differs')
    # Values captured during the existing baseline evaluation, no re-solve.
    rows=src.drop(columns=list(stored.columns),errors='ignore').join(stored,how='left')
    field={**result,'rows':rows}
    # Current layout baseline, all subsequent options explicitly non-adopted.
    doc=ref.document();ref.update_header(doc,SimpleNamespace(workflow_key='bridge_beam',workflow_label='Deck Slab Review',metadata=SimpleNamespace(project_name=project)))
    doc.core_properties.title='Deck Slab - Integrated Design Review';doc.core_properties.author='';doc.core_properties.subject=VERSION
    footer=doc.sections[0].footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run('DESIGN REVIEW  |  ');f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),'PAGE');footer._p.append(f)
    doc.sections[0].footer_distance=Cm(.8)
    def image(fig,caption,width=16.,height=420):
        fig.update_layout(width=1200,height=height,font_size=21,title_font_size=24)
        png=renderer(fig) if renderer else plotly_figure_to_png_bytes(fig,scale=2)[0]
        if not png or not png.startswith(b'\x89PNG\r\n\x1a\n'):raise ValueError('Required report figure unavailable: '+caption)
        p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.space_after=Pt(1)
        p.add_run().add_picture(BytesIO(png),width=Cm(width));para(doc,caption)
    with static_image_export_session():
        head(doc,'Deck Slab | Integrated Design Review')
        para(doc,'AASHTO LRFD Bridge Design Specifications, 9th Edition (2020)  •  SI units')
        para(doc,'REVIEW REQUIRED — scoped design study; not approved for construction.',bold=True)
        from .railway_udl145_word import append_section
        if result.get('load_basis_status')=='SOURCE MATCHED':
            if append_section(doc,result.get('load_basis'), heading='Railway load basis and U20 equivalent UDL'):
                doc.add_page_break()
        elif (result.get('load_basis') or {}).get('railway_udl'):
            para(doc,'Railway load derivation omitted: recorded basis is not matched to the current CSI import. Imported actions are unchanged.')
        head(doc,'1  Design basis and current layout',2)
        h=src['Thickness (mm)'];table(doc,['Parameter','Stored value'],[
            ('Concrete strength',fmt(steel.fc,1)+' MPa'),('Local slab thickness',fmt(h.min(),1)+'–'+fmt(h.max(),1)+' mm'),
            ('Native ULS / retained',f"{len(src)} / {int(src[INCLUDED].sum())}"),('Service records (current layout)',base['service_rows']),
            ('Exposure class / target D/C',f'{sig[3]} / {sig[5]:.2f}'),('Joint source coverage','Complete within scoped gate' if study['complete_coverage'] else 'INCOMPLETE / REVIEW')])
        table(doc,['Mat','Arrangement','As (mm²/m)','fy (MPa)','dc (mm)'],[(g,f'DB{d:g}@{s:g}',fmt(a,1),fmt(fy,0),fmt(c,1)) for g,d,s,a,fy,c in zip(GROUPS,steel.diameter,steel.spacing,steel.area,steel.fy,steel.centre)])
        g=base['uls']['field_governor'];match=rows
        for k in ('AreaElem','Joint','OutputCase','StepType','StepNum'):
            if k in g and k in match:match=match.loc[match[k].isna() if pd.isna(g[k]) else match[k].eq(g[k])]
        if len(match)!=1:raise ValueError('Stored ULS governor does not identify a unique source row')
        point=match.iloc[0]
        section=section_figure(field,point);section.update_layout(margin=dict(l=65,r=25,t=60,b=55))
        image(section,'Fig. 1  Current reinforcement at nominal N–M governing source; transverse cut (left), longitudinal cut (right); representative 1 m strips.',height=390)
        para(doc,f"Current ULS known D/C = {fmt(base['uls_dc'])}; Service known D/C = {fmt(base['sls_dc'])}. Status: {base['status']}.")
        checks=base['uls']['summary'];known=checks.sort_values('Max D/C',ascending=False).head(3)
        table(doc,['Top directional ULS checks','D/C','Status'],[(r.Check,fmt(r['Max D/C']),r.Status) for _,r in known.iterrows()])
        doc.add_page_break();head(doc,'2  Required reinforcement contours')
        para(doc,'Current layout • N–M field only • common scale (mm²/m). Smooth display is not a design value. Grey indicates unavailable or excluded scope.')
        figs=steel_figures(field,ALL_CASES,'Smooth contour')
        for i,g in enumerate(GROUPS):
            f=figs[g];f.update_layout(showlegend=False,title=None,margin=dict(l=72,r=115,t=12,b=58),xaxis_tickfont_size=20,yaxis_tickfont_size=20)
            image(f,f'Fig. {i+2}  {g} | diamond = mapped source maximum.',height=300)
            retained=rows.loc[rows[INCLUDED]];col=g+' As required (mm²/m)';known=retained.loc[retained[col].notna()]
            if len(known):
                p=known.loc[known[col].idxmax()];para(doc,f"Raw retained maximum: {fmt(p[col],1)} mm²/m | {ident(p)}")
            else:para(doc,'Raw retained maximum unavailable.')
        doc.add_page_break();head(doc,'3  Governing checks and calculation trace')
        para(doc,'Current layout. Concurrent native actions; maxima from different cases are not combined.')
        table(doc,['ULS N–M source','Value'],[('Element / joint / case / step',ident(point)),('X / Y (m)',fmt(point['X (m)'])+' / '+fmt(point['Y (m)'])),('Nx / Ny / Nxy (kN/m)',' / '.join(fmt(point[k],2) for k in ('Nx','Ny','Nxy'))),('Mx / My / Mxy (kNm/m)',' / '.join(fmt(point[k],2) for k in ('Mx','My','Mxy'))),('Vx / Vy (kN/m)',' / '.join(fmt(point[k],2) for k in ('Vx','Vy'))),('N–M field D/C',fmt(base['uls']['field_dc']))])
        table(doc,['Mat','As required (mm²/m)','As provided (mm²/m)','As ratio'],[(g,fmt(point[g+' As required (mm²/m)'],1),fmt(steel.area[i],1),fmt(point[g+' D/C'])) for i,g in enumerate(GROUPS)])
        gov=base['sls_governor'];head(doc,'Service crack control | Article 5.6.7',2)
        para(doc,ident(gov)+' | '+str(gov['Mat']))
        keys=('N (kN/m)','M (kNm/m)','Thickness (mm)','Gross tension (MPa)','Trigger (MPa)','fss (MPa)','fss limit (MPa)','dc (mm)','beta_s','Spacing (mm)','Crack spacing max (mm)','Stress D/C','Crack spacing D/C','General spacing D/C','Clear spacing D/C','D/C')
        table(doc,['Parameter','Value','Parameter','Value'],[(a,fmt(gov.get(a)),b,fmt(gov.get(b))) for a,b in zip(keys[:8],keys[8:])])
        # Editable native equation objects; substitution uses stored values, not a new solve.
        if gov.get('Crack spacing required') and math.isfinite(float(gov.get('fss (MPa)',math.nan))) and gov['fss (MPa)']>0:
            gamma=1. if sig[3]==1 else .75
            para(doc,'Stress limit: fss ≤ 0.60 fy. Spacing limit (mm):')
            _equation(doc,'s_max = 122588.78 γ_e / (β_s f_ss) − 2 d_c',compact=True)
            para(doc,f"= 122588.78 × {gamma:g} / ({gov['beta_s']:.4f} × {gov['fss (MPa)']:.3f}) − 2 × {gov['dc (mm)']:.2f} = {fmt(gov['Crack spacing max (mm)'],2)} mm (stored).")
        else:para(doc,'Crack-spacing expression not activated at this governing source; do not substitute a zero steel stress.')
        doc.add_page_break();head(doc,'4  Integrated reinforcement alternatives')
        para(doc,f"{len(study['trials'])} tested layouts; {sum(bool(t['eligible']) for t in study['trials'])} within known numeric target. Bounded search, no automatic adoption.")
        shortlist=[x for x in study['ranked'] if x['eligible']][:5]
        zone=saved.get('zone');prefs=study.get('construction');ct=None
        if prefs is not None:
            from concrete_pmm_pro.analysis import slab_detailopt129 as construction
            ct=construction.compare(result,study,zone,prefs)
            # Keep the unfiltered least-steel reference and the actual Analysis
            # decision trials; avoid a long, disconnected shortlist table.
            ids={shortlist[0]['trial']} if shortlist else set()
            if not ct.empty:
                for name in ct.loc[ct.Decision.isin(['Least nominal steel','Simple grid','Least nominal steel / Simple grid']),'Alternative']:
                    if name.startswith('Trial '):ids.add(int(name.split()[-1]))
            shortlist=[x for x in study['ranked'] if x['eligible'] and x['trial'] in ids]
        selected=[base]+[x for x in shortlist if x['trial']!=0]
        table(doc,['Trial','Top L / Bottom L','Top T / Bottom T','kg/m²','ULS','SLS','Status'],[(x['trial'],*[ ' / '.join(f'DB{d:g}@{p:g}' for d,p in zip(x['steel'].diameter[i:i+2],x['steel'].spacing[i:i+2])) for i in (0,2)],fmt(x['mass_kg_m2'],2),fmt(x['uls_dc']),fmt(x['sls_dc']),x['status']) for x in selected])
        if not shortlist:para(doc,'No eligible layout in the tested catalogue. Review governing checks and coverage.',bold=True)
        else:
            q=shortlist[0];head(doc,f"Least nominal steel before preferences | Trial {q['trial']}",2)
            para(doc,'Required straight development reference, not verified available anchorage (Article 5.10.8.2).')
            table(doc,['Mat','Required ld (mm)'],[(g,fmt(v,0)) for g,v in zip(GROUPS,q['ld_mm'])])
            para(doc,'Service governor: '+ident(q['sls_governor']))
        if prefs is not None:
            head(doc,'Construction preferences',2)
            para(doc,f'Minimum pitch {prefs[0]} mm; at most {prefs[1]} bar diameters and {prefs[2]} spacing types. Preferences are not code limits.')
            if ct.empty:para(doc,'No complete numeric alternative available for construction comparison.')
            else:
                good=ct[ct['Preferences met']]
                para(doc,f'{len(good)} of {len(ct)} numerical alternatives match the preferences. All remain REVIEW REQUIRED.')
                # Include the decision rows from Analysis, plus the zone if present.
                selected_ct=ct.loc[ct.Decision.isin(['Least nominal steel','Simple grid','Least nominal steel / Simple grid']) | ct.Alternative.eq('Continuous + supplemental')]
                if not good.empty and selected_ct.empty:raise ValueError('Missing construction decision evidence')
                if good.empty:para(doc,'No tested numerical alternative matches all construction preferences.')
                if not selected_ct.empty:
                    table(doc,['Alternative','Decision / preference','kg/m²','ULS','SLS'],[(v['Alternative'],v['Decision'] if v['Preferences met'] else v['Preference issue'],fmt(v['Steel (kg/m²)'],2),fmt(v['ULS D/C']),fmt(v['SLS D/C'])) for _,v in selected_ct.iterrows()])
                para(doc,'Nominal quantities include supplemental extensions where applicable; exclude laps, hooks, waste and labour.')
        head(doc,'5  Continuous and supplemental reinforcement').paragraph_format.page_break_before=True
        if zone:
            d=zone['detail'];para(doc,f"{zone['status']} | ULS {fmt(zone['uls_dc'])} | SLS {fmt(zone['sls_dc'])} | {zone['service_covered']} Service records.")
            image(detail_figure(d),'Fig. 6  Proposed core and supplemental intervals. Group lines, not individual bars.',height=390)
            para(doc,f"Nominal quantity: {fmt(d['detail_mass'],1)} kg; uniform reference: {fmt(d['uniform_mass'],1)} kg. No laps, hooks or waste included.")
            if len(d['schedule']):table(doc,['Mat / mark','Start–end (m)','Extension target (m)','ld (mm)'],[(r['Mat']+' / '+r['Mark'],fmt(r['Start (m)'],2)+'–'+fmt(r['End (m)'],2),fmt(r['Extension target (m)'],2),fmt(r['ld reference (mm)'],0)) for _,r in d['schedule'].iterrows()])
        else:para(doc,'No current integrated zone comparison. '+str(saved.get('zone_error') or 'Uniform layouts only.'))
        head(doc,'6  Scope and evidence register',2)
        para(doc,SCOPE)
        para(doc,'Service source: '+str(saved.get('service_filename') or 'Filename not recorded')+' | SHA-256: '+sig[2])
        para(doc,'ULS input fingerprint: '+str(result['fingerprint'])+' | '+VERSION+' / '+INTEGRATED)
        para(doc,'Complete trial and zone CSVs remain available in Analysis. This supplement does not replace the main structural calculation report.')
    out=BytesIO();doc.save(out);return out.getvalue()
