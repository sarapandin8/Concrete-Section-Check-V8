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
r['fingerprint']='qa-synthetic-130';r['connections']={};r['samples_per_element']=4
from concrete_pmm_pro.analysis import slab_detailopt129 as build
q=joint.search(r,service,coverage,params,construction=build.DEFAULT,progress=lambda v,t:print(t,flush=True))

from concrete_pmm_pro.reporting import slab_report123 as report
from playwright.sync_api import sync_playwright
from pathlib import Path
import hashlib,base64
z=zoning.search(r,params);v=joint.check_zoning(r,service,coverage,params,z) if z['zones'] else None
sig=(joint.VERSION,r['fingerprint'],hashlib.sha256(service.to_csv(index=False).encode()).hexdigest(),2,True,1.,None,(),build.DEFAULT)
saved={'signature':sig,'study':q,'zone':v,'service_filename':'QA synthetic Service actions (CSV digest)'}
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1400,'height':900},device_scale_factor=1)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    from plotly.offline import get_plotlyjs
    page.set_content('<html><body><div id="plot"></div><script>'+get_plotlyjs()+'</script></body></html>')
    def render(fig):
        data=page.evaluate("async f=>{await Plotly.newPlot('plot',f.data,f.layout,{staticPlot:true});return await Plotly.toImage('plot',{format:'png',width:f.layout.width,height:f.layout.height,scale:2});}",json.loads(fig.to_json()))
        return base64.b64decode(data.split(',',1)[1])
    Path(sys.argv[1]).write_bytes(report.build(r,saved,project='QA synthetic deck - not project data',renderer=render))
    print('Chromium errors',errors);assert not errors;browser.close()
print('Trials',len(q['trials']),'eligible',sum(t['eligible'] for t in q['trials']),'zone',v['status'] if v else None)
