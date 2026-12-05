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
raw=pd.DataFrame(meta)
from concrete_pmm_pro.analysis import slab_advisor118 as a, slab_aashto63 as c, slab_design66 as d, slab_top65 as t
for direction,*_ in c.AXES:raw[direction+' local support region']=False
params={'shear_max_aggregate_mm':20.,'shear_aggregate_confirmed':True}
rows=pd.concat([raw,c.section_checks(raw,steel,aggregate_mm=20.)],axis=1)
r={'rows':rows,'steel':steel,'support_faces':pd.DataFrame(),'incomplete':False,'summary':c._summary(rows),'clear_spacing':t.clear_spacing(steel,params)}
r['mat_envelopes']=t.bending_envelopes(r,r['clear_spacing'])
r['reinforcement_proposal']=d.propose(r,params)
study=a.search(r,params)
table=a.table(study)
print(table.to_string(index=False))
print('source rows',len(raw),'elements',len(els),'total trials',len(study['trials']))
print('numeric within limits',sum(x['known_numeric_within_limits'] for x in study['trials']))
print('rechecked native rows',sum(x.get('native_rechecked',0) for x in study['trials']))
print('current',study['trials'][0]['mass_kg_m2'],study['trials'][0]['max_dc'])
print('rank1',study['ranked'][0]['mass_kg_m2'],study['ranked'][0]['max_dc'])
table.to_csv(sys.argv[1],index=False)
for candidate in study['ranked'][:3]:
 print(candidate['label'],candidate.get('field_governor'),candidate.get('summary').to_string(index=False) if 'summary' in candidate else candidate['reason'])
