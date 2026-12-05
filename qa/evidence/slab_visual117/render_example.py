"""Standalone Chromium QA preview. Synthetic source only; not Streamlit UI."""
import os,sys,math,json
sys.path[:0]=[os.getcwd(),os.path.join(os.getcwd(),'tests')]
import conftest
import numpy as np,pandas as pd
from types import SimpleNamespace
from html import escape
from concrete_pmm_pro.analysis import slab_shell56 as e
from concrete_pmm_pro.analysis.slab_connections59 import INCLUDED
from concrete_pmm_pro.visualization.slab_shell56 import plan_figure,element_envelope,ALL_CASES
from concrete_pmm_pro.visualization.slab_visual117 import *
from plotly.offline import get_plotlyjs
els={};meta=[];mom=[];mem=[];n=0
for i in range(20):
 for j in range(8):
  x=i*1.25;y=j*.75;eid=f'E{i:02d}-{j:02d}'
  p=np.array([[x,y],[x+1.25,y],[x+1.25,y+.75],[x,y+.75]]);els[eid]=p
  for k,(xx,yy) in enumerate(p):
   q=math.exp(-((xx-12.5)/6)**2);v=math.cos(yy*math.pi/1.5)
   m=[25+65*q-38*math.cos(xx*math.pi/12.5),20+75*q*v,8*math.sin(yy*math.pi/3)*q];a=[8+6*q,5,3]
   mom.append(m);mem.append(a);meta.append({'Thickness (mm)':300.,'Area':'QA','AreaElem':eid,'Joint':str(n),'OutputCase':'QA synthetic','StepType':'Max','StepNum':0,'X (m)':xx,'Y (m)':yy,INCLUDED:True,**dict(zip(('Nx','Ny','Nxy','Mx','My','Mxy','Vx','Vy'),a+m+[0,0])),**dict(zip(('F11','F22','F12','M11','M22','M12','V13','V23'),a+m+[0,0]))});n+=1
steel=e.SlabSteel(np.full(4,np.pi*16**2/4*1000/150),np.full(4,390.),np.array([64.,64.,48.,48.]),np.full(4,16.),np.full(4,150.),35.)
rows=pd.concat([pd.DataFrame(meta),e.section_check(np.full(n,300.),np.array(mem),np.array(mom),np.zeros((n,2)),steel)],axis=1)
r={'rows':rows,'steel':steel,'geometry':SimpleNamespace(elements=els,parent_axes={1:{'long':np.array([1.,0.,0.])}}),'connections':{},'fingerprint':'synthetic-visual117','code':'AASHTO LRFD 9th Edition'}
view='Bottom longitudinal';case=ALL_CASES;s=element_envelope(r,view=view,case=case);elem=s['Map D/C'].idxmax();row=s.loc[elem].copy();row['AreaElem']=elem
idx=default_record(source_records(r,elem),row);row=rows.loc[idx]
fig=plan_figure(r,view=view,case=case,display_mode='Smooth contour');token=context_token(r,view,case);add_pick_points(fig,r,token);fig.update_layout(height=445)
section=section_figure(r,row);section.update_layout(height=320)
table=mat_table(r,row).to_html(index=False,float_format=lambda x:f'{x:,.2f}',border=0)
html='''<!doctype html><html><head><meta charset="utf-8"><style>body{margin:24px;font-family:Arial;color:#25364a;background:#f5f7fa}h1{font-size:23px;margin:0}h2{font-size:16px;margin:0 0 8px}p{font-size:13px;color:#526378;margin:6px 0 12px}.panel{background:#fff;border:1px solid #d8e1e9;border-radius:8px;padding:12px;margin:10px 0}.detail{display:grid;grid-template-columns:1.1fr 1fr;gap:14px}table{border-collapse:collapse;width:100%;font-size:11px}th{text-align:left;background:#edf2f6}td,th{padding:8px 5px;border-bottom:1px solid #e0e6ec}td:not(:first-child){text-align:right}</style><script>'''+get_plotlyjs()+'''</script></head><body><h1>Concrete Section Pro · Deck slab source inspector</h1><p>SLAB.VISUAL117 · synthetic QA shell actions · actual N–M field solver · not a native Streamlit screenshot</p><div class="panel">'''+fig.to_html(full_html=False,include_plotlyjs=False,div_id='plan',config={'displayModeBar':False})+f'''<p>Click an element centre marker to inspect the native record. Current QA source: {escape(elem)} · {escape(record_label(row))} · X={row['X (m)']:.3f} m · Y={row['Y (m)']:.3f} m</p><p id="event">Selection test: ready</p></div><div class="detail"><div class="panel"><h2>Local reinforcement section</h2>'''+section.to_html(full_html=False,include_plotlyjs=False,config={'displayModeBar':False})+'''<p>Representative 1 m strips. Bar phase illustrative; actual depth, diameter and spacing.</p></div><div class="panel"><h2>Four-mat source record</h2>'''+table+'''<p>Required steel: N–M field only. Combined N–M–V, detailing, fatigue, punching and SLS remain separate.</p></div></div><script>window.pick=null;window.qaElement='''+json.dumps(elem)+''';document.getElementById('plan').on('plotly_selected',e=>{window.pick=e?.points?.map(p=>p.customdata);document.getElementById('event').textContent='Selection test: '+JSON.stringify(window.pick)})</script></body></html>'''
open(sys.argv[1],'w').write(html)
print('QA source',elem,idx,'rows',len(rows),'token',token)
