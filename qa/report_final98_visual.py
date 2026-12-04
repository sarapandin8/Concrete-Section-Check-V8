"""Scoped QA of new decision register and figure binding using Chromium, not Kaleido."""
from pathlib import Path
from unittest.mock import patch
from io import BytesIO
from zipfile import ZipFile
import base64, json, hashlib
import pandas as pd
import plotly
from playwright.sync_api import sync_playwright
from tests.test_report_verification97 import report
from tests.test_rc_pmm_solver import _sample_analysis_input
from concrete_pmm_pro.core.models import LoadCase
from concrete_pmm_pro.serviceability import run_gross_section_sls_stress_check,ServiceabilitySettings
from concrete_pmm_pro.reporting.workflow_reports import equations,control,serviceability
from concrete_pmm_pro.reporting.workflow_figures import beam,stress_points
from concrete_pmm_pro.reporting.span_figures import prepare_span_figure
from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report,build_evidence_zip
from concrete_pmm_pro.reporting.report_models import ReportMetadata


def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    r=report();r.workflow_label='Bridge Beam Girder';r.metadata=ReportMetadata(report_title='Structural Design Calculation — QA example',project_name='Hypothetical beam',revision='QA98',note='Illustrative shear data; section service stresses calculated by the existing solver. Not for design issue.')
    rows=pd.DataFrame([{'Case':'ULS A','Station x (m)':x,'Source ItemType':b,'Source row set':1,'Demand kN':v,'Abs demand kN':abs(v),'φVn kN':200.,'Strength D/C value':abs(v)/200.,'Detailing D/C value':1.8 if x==0 and b=='Max' else .7,'Governing D/C value':max(abs(v)/200.,1.8 if x==0 and b=='Max' else .7),'Status':'FAIL' if x==0 and b=='Max' else 'PASS'} for b,values in [('Max',[100,80,20]),('Min',[-180,-60,-10])] for x,v in zip([0,5,10],values)])
    c=r.chapters[6];c.title='ULS Shear — Stored Example';c.status='FAIL';row=rows.iloc[0].to_dict();control(r,'Shear','FAIL',row,'Illustrative shear rows',r.code,analysis_utilization='Strength 0.500; Detailing 1.800',decision_reason='Detailing failure controls');equations(c,row,'Shear | ULS A | x=0 m',r.code);c.table('Stored shear rows',rows,'Hypothetical QA fixture');r.raw_tables['Shear source']=rows
    spec={'kind':'workflow82','plot':'beam','plot_check':'Shear','title':'Shear demand and resistance','caption':'Illustrative simultaneous source rows. The detailing failure is retained in the decision summary.','analysis_control':{'Station':'0 m','Case':'ULS A','Status':'FAIL'}};c.figures=[spec]
    model=_sample_analysis_input();model.load_cases=[LoadCase(name='SLS QA',Pu_N=500000,Mux_Nmm=80000000,load_type='SLS')];summary=run_gross_section_sls_stress_check(model,ServiceabilitySettings(enabled=True));serviceability(r,{'serviceability_summary':summary},False)
    r.chapters=[c,r.chapters[7]];r.chapters[1].title='SLS Stress — Calculated Example';r.status='FAIL';r.warnings=['QA example only.']
    state={'beam_girder_system_settings':{'span_length_m':10}}
    plots=[prepare_span_figure(beam(rows,spec),state,spec),stress_points(pd.DataFrame(r.chapters[1].figures[0]['data']),'Section service stress by case and check point')]
    js=Path(plotly.__file__).parent/'package_data'/'plotly.min.js';count=0
    def renderer(fig,**kwargs):
        nonlocal count
        count+=1
        page.evaluate('async p => {await Plotly.newPlot("chart",p.data,p.layout,{staticPlot:true});}',json.loads(fig.to_json()))
        url=page.evaluate('async () => await Plotly.toImage("chart",{format:"png",scale:1.5})');blob=base64.b64decode(url.split(',')[1]);(out/f'chart_{count}.png').write_bytes(blob);return blob,[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage']);page=browser.new_page(viewport={'width':1600,'height':1200});page.set_content('<div id="chart"></div>');page.add_script_tag(path=str(js))
        with patch('concrete_pmm_pro.reporting.bg40_word.source_signature',return_value='qa'),patch('concrete_pmm_pro.reporting.bg40_word.build_report_figure',side_effect=plots),patch('concrete_pmm_pro.reporting.bg40_word.plotly_figure_to_png_bytes',side_effect=renderer):
            blob=build_bg40_word_report(r,{},compact=True)
        browser.close()
    (out/'CSP98_Example.docx').write_bytes(blob);ev=build_evidence_zip(r,blob);(out/'Evidence.zip').write_bytes(ev)
    with ZipFile(BytesIO(ev)) as z:
        paths=[p for p in z.namelist() if p.startswith('figures/')];assert len(paths)==2 and all(z.read(p)==(out/f'chart_{i}.png').read_bytes() for i,p in enumerate(paths,1))
        assert json.loads(z.read('Provenance.json'))['word_sha256']==hashlib.sha256(blob).hexdigest()
    (out/'visual.json').write_text(json.dumps({'figures':count,'exact_image_and_word_hash_parity':True,'plotly':plotly.__version__,'native_kaleido':False,'actual_sls_kernel':True,'shear_fixture':'synthetic'},indent=2))

if __name__=='__main__':
    import sys
    run(sys.argv[1])
