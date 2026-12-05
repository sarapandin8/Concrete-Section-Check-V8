"""Standalone Chromium QA preview. Synthetic source only; not Streamlit UI."""
import os,sys,math,json
sys.path[:0]=[os.getcwd(),os.path.join(os.getcwd(),'tests')]
import conftest
import numpy as np,pandas as pd
from types import SimpleNamespace
from concrete_pmm_pro.analysis import slab_shell56 as e
from concrete_pmm_pro.analysis.slab_connections59 import INCLUDED
from concrete_pmm_pro.visualization.slab_shell56 import plan_figure,element_envelope,ALL_CASES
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

# Independent synthetic Service action functions; no factored ULS rescaling.
from concrete_pmm_pro.analysis import slab_crack121 as cc
service=raw[['Area','AreaElem','Joint','X (m)','Y (m)','Thickness (mm)']].copy()
x=service['X (m)'].to_numpy();y=service['Y (m)'].to_numpy();bump=np.exp(-((x-12.5)/5.5)**2)
service['OutputCase']='QA-Service';service['StepType']='Static';service['StepNum']=0
service['Nx']=10+12*bump;service['Ny']=4.;service['Nxy']=0.
service['Mx']=15+53*bump;service['My']=32*np.cos(y*np.pi/1.5)*bump;service['Mxy']=0.
coverage=pd.DataFrame([{'OutputCase':'QA-Service','StepType':'Static','Expected corners':len(service),'Present corners':len(service),'Missing corners':0}])
choices=[(q['label']+f" · Trial {q['trial']}",q['steel'],q['max_dc']) for q in study['ranked'] if q['trial'] and q['known_numeric_within_limits']][:3]
results=cc.compare(r,service,coverage,params,candidates=choices)
summary=[]
for q in results:
 res=q['result'];g=res['governor'];summary.append({'Alternative':q['label'],'ULS known D/C':q['uls_dc'] if q['uls_dc'] is not None else study['trials'][0]['max_dc'],'SLS known D/C':res['max_dc'],'Governing mat':g['Mat'],'Steel stress MPa':g['fss (MPa)'],'Actual spacing mm':g['Spacing (mm)'],'Crack spacing max mm':g['Crack spacing max (mm)'],'Steel stress D/C':g['Stress D/C'],'Crack spacing D/C':g['Crack spacing D/C'],'Source row':g['Source row'],'Status':res['status'],'Rows':len(res['rows'])})
 assert res['rows']['Residual (MPa)'].max()<1e-8
print(pd.DataFrame(summary).to_string(index=False));print('elements',len(els),'native service records',len(service),'candidates',len(results))
pd.DataFrame(summary).to_csv(sys.argv[1],index=False)
results[0]['result']['rows'].to_csv(sys.argv[2],index=False)
from concrete_pmm_pro.visualization.slab_crack121 import figure
figure(results[0]['result']).write_html(sys.argv[3],include_plotlyjs=True)
