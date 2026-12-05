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


# Independent synthetic Service action functions; no factored ULS rescaling.
from concrete_pmm_pro.analysis import slab_crack121 as cc
service=raw[['Area','AreaElem','Joint','X (m)','Y (m)','Thickness (mm)']].copy()
x=service['X (m)'].to_numpy();y=service['Y (m)'].to_numpy();bump=np.exp(-((x-12.5)/5.5)**2)
service['OutputCase']='QA-Service';service['StepType']='Static';service['StepNum']=0
service['Nx']=10+12*bump;service['Ny']=4.;service['Nxy']=0.
service['Mx']=15+53*bump;service['My']=32*np.cos(y*np.pi/1.5)*bump;service['Mxy']=0.
coverage=pd.DataFrame([{'OutputCase':'QA-Service','StepType':'Static','StepNum':0,'Expected corners':len(service),'Present corners':len(service),'Missing corners':0}])
from concrete_pmm_pro.analysis import slab_integrated122 as joint, slab_optimize119 as zoning
from types import SimpleNamespace
r['geometry']=SimpleNamespace(elements=els,parent_axes={'QA':{'long':np.array([1.,0.,0.])}})
r.update(fingerprint='synthetic-visualpro128',connections={},samples_per_element=4)
q=joint.search(r,service,coverage,params,target=.95,progress=lambda v,t:print(t,flush=True))
table=joint.table(q)
print(table.to_string(index=False),flush=True)
print('eligible',sum(v['eligible'] for v in q['trials']),'trials',len(q['trials']),'complete',q['complete_coverage'],flush=True)
table.to_csv(sys.argv[1],index=False)


from concrete_pmm_pro.visualization.slab_visualpro128 import comparison,_trial_result
from concrete_pmm_pro.visualization.slab_smooth116 import steel_figures,MODES
from plotly.offline import get_plotlyjs
from pathlib import Path
best=next(t for t in q['ranked'] if t['eligible']); trial=best['trial']
figs,layout=comparison(r,q,trial,'Bottom longitudinal',MODES[1])
base=_trial_result(r,q['trials'][0]);four=steel_figures(base,ALL_CASES,MODES[1],isolines=True)
print('trial',trial,'peak',[(f.layout.meta['native_peak'],f.layout.meta['shared_maximum']) for f in figs],flush=True)
print('isoline counts',[sum(str(t.name).startswith('Isoline') for t in f.data) for f in figs],flush=True)
assert figs[0].layout.meta['shared_maximum']==figs[1].layout.meta['shared_maximum']
assert all(any(t.name.startswith('Gov. D/C') for t in f.data) for f in figs)
for f in [*figs,*four.values()]:f.update_layout(height=340)
html='<!doctype html><html><head><meta charset="utf-8"><style>body{margin:24px;font-family:Arial;color:#25364a;background:#f5f7fa}h1{font-size:23px;margin:0}h2{font-size:16px;margin:10px 0}p{font-size:13px;color:#526378;margin:6px 0 12px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.panel{background:#fff;border:1px solid #d8e1e9;border-radius:8px;padding:8px}table{border-collapse:collapse;width:100%;font-size:12px;background:white}td,th{padding:5px 10px;text-align:left;border-bottom:1px solid #e0e6ec}</style><script>'+get_plotlyjs()+'</script></head><body><h1>Concrete Section Pro · Deck Visual Pro</h1><p>SLAB.VISUALPRO128 · synthetic QA shell forces · native field solver results · not Streamlit UI</p><h2>Before / after · Bottom longitudinal N–M field D/C</h2><p>Same source forces and common D/C color scale. Isolines are display-only. Diamonds mark source maxima. Overall acceptance remains REVIEW / FAIL.</p>'
section=lambda fs:'<div class="grid">'+''.join('<div class="panel">'+f.to_html(full_html=False,include_plotlyjs=False,config={'displayModeBar':False})+'</div>' for f in fs)+'</div>'
html+=section(figs)+layout.to_html(index=False,float_format=lambda x:f'{x:,.1f}',border=0)+'<h2>Original required reinforcement · four mats</h2><p>Common mm²/m scale. Raw maxima retained; interpolation and isolines are not design values.</p>'+section([four[g] for g in ('Top longitudinal','Top transverse','Bottom longitudinal','Bottom transverse')])+'</body></html>'
Path(sys.argv[2]).write_text(html)
print('figure count',len(figs)+len(four),'field evidence rows',sum(len(t['uls'].get('comparison_field',t['uls'].get('stored_field',[]))) for t in q['trials'] if t['uls']),flush=True)
