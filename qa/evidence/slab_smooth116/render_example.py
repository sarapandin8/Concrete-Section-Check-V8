import os,sys,math
sys.path.insert(0,os.getcwd());sys.path.insert(0,os.path.join(os.getcwd(),'tests'));import conftest
import numpy as np,pandas as pd
from types import SimpleNamespace
from concrete_pmm_pro.analysis import slab_shell56 as e
from concrete_pmm_pro.analysis.slab_connections59 import INCLUDED
from concrete_pmm_pro.visualization.slab_smooth116 import steel_figures,MODES
from plotly.offline import get_plotlyjs
# Synthetic shell forces, calculated through the unchanged existing N-M field solver.
els={};meta=[];mom=[];mem=[];n=0
for i in range(20):
 for j in range(8):
  x=i*1.25;y=j*.75;eid=f'E{i:02d}-{j:02d}'
  p=np.array([[x,y],[x+1.25,y],[x+1.25,y+.75],[x,y+.75]]);els[eid]=p
  for k,(xx,yy) in enumerate(p):
   q=math.exp(-((xx-12.5)/6)**2);v=math.cos(yy*math.pi/1.5)
   mom.append([25+65*q-38*math.cos(xx*math.pi/12.5),20+75*q*v,8*math.sin(yy*math.pi/3)*q]);mem.append([8+6*q,5,3]);meta.append({'AreaElem':eid,'Joint':str(n),'OutputCase':'QA synthetic','StepType':'Max','StepNum':0,'X (m)':xx,'Y (m)':yy,INCLUDED:True});n+=1
steel=e.SlabSteel(np.full(4,1300.),np.full(4,390.),np.array([55.,55.,70.,70.]),np.full(4,16.),np.full(4,150.),35.)
rows=pd.concat([pd.DataFrame(meta),e.section_check(np.full(n,300.),np.array(mem),np.array(mom),np.zeros((n,2)),steel)],axis=1)
# mark one cell unavailable, and one geometry gap for QA.
rows.loc[rows.AreaElem.eq('E09-03'),[g+' As required (mm²/m)' for g in e.GROUPS]]=np.nan
r={'rows':rows,'geometry':SimpleNamespace(elements=els,parent_axes={1:{'long':np.array([1.,0.,0.])}}),'connections':{}}
figs=steel_figures(r,'All imported ULS cases',MODES[1]);html='<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{margin:24px;font-family:Arial;color:#25364a;background:#fff}h1{font-size:22px;margin:0}p{font-size:13px;color:#526378;margin:6px 0 12px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.panel{border:1px solid #d8e1e9;border-radius:8px;overflow:hidden}</style><script>'+get_plotlyjs()+'</script></head><body><h1>Concrete Section Pro · Required reinforcement contours</h1><p>QA synthetic shell actions · N–M field solver · display-only interpolation · common scale · raw maxima retained</p><div class="grid">'
for name in ('Top longitudinal','Top transverse','Bottom longitudinal','Bottom transverse'):
 f=figs[name];f.update_layout(height=365);html+='<div class="panel">'+f.to_html(full_html=False,include_plotlyjs=False,config={'displayModeBar':False})+'</div>'
html+='</div><p>Grey = unavailable. This is a computed QA example, not a project slab or a native Streamlit screenshot.</p></body></html>'
open('/tmp/csp115/preview.html','w').write(html)
