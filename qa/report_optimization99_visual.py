"""Render real stored SLS point results through native Analysis figure builders.
Chromium is a QA renderer only; production remains pinned Kaleido.
"""
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from io import BytesIO
import base64,json,hashlib
import plotly
from playwright.sync_api import sync_playwright
from concrete_pmm_pro.core.models import LoadCase
from concrete_pmm_pro.serviceability import run_gross_section_sls_stress_check,ServiceabilitySettings
from concrete_pmm_pro.reporting.workflow_reports import serviceability
from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report,build_evidence_zip
from concrete_pmm_pro.reporting.report_models import ReportMetadata
from concrete_pmm_pro.reporting.native_figures99 import figure_digest
from concrete_pmm_pro.reporting.bg40_data import build_report_figure
from tests.test_rc_pmm_solver import _sample_analysis_input
from tests.test_report_verification97 import report

def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    model=_sample_analysis_input();model.load_cases=[LoadCase(name='SLS QA',Pu_N=500000,Mux_Nmm=80000000,load_type='SLS')]
    summary=run_gross_section_sls_stress_check(model,ServiceabilitySettings(enabled=True))
    state={'section_geometry':model.section_geometry,'serviceability_summary':summary}
    r=report();r.workflow_label='Section service stress QA';r.metadata=ReportMetadata(report_title='Structural Design Calculation',project_name='Hypothetical section — native chart QA',revision='QA99',note='Hypothetical input; existing solver results. Not for design issue.')
    serviceability(r,state,False);r.chapters=[r.chapters[7]];r.chapters[0].title='SLS Stress — Stored Analysis Results';r.status=summary.overall_status;r.warnings=['Illustrative QA model, not a project design.']
    expected=[figure_digest(build_report_figure(state,s)) for s in r.chapters[0].figures]
    js=Path(plotly.__file__).parent/'package_data'/'plotly.min.js';count=0
    def renderer(fig,**kwargs):
        nonlocal count
        assert figure_digest(fig)==expected[count]
        assert kwargs['scale']==2
        count+=1
        p=json.loads(fig.to_json())
        page.evaluate('async p => {await Plotly.newPlot("chart",p.data,p.layout,{staticPlot:true});}',p)
        url=page.evaluate('async () => await Plotly.toImage("chart",{format:"png",scale:2})')
        blob=base64.b64decode(url.split(',')[1]);(out/f'chart_{count}.png').write_bytes(blob);return blob,[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1200,'height':1000});page.set_content('<div id="chart" style="width:900px;height:650px"></div>');page.add_script_tag(path=str(js))
        with patch('concrete_pmm_pro.reporting.bg40_word.source_signature',return_value=r.signature),patch('concrete_pmm_pro.reporting.bg40_word.plotly_figure_to_png_bytes',side_effect=renderer):
            blob=build_bg40_word_report(r,state,compact=True)
        browser.close()
    (out/'CSP99_Native_SLS_Example.docx').write_bytes(blob)
    ev=build_evidence_zip(r,blob);(out/'Evidence.zip').write_bytes(ev)
    with ZipFile(BytesIO(ev)) as z:
        paths=[p for p in z.namelist() if p.startswith('figures/')]
        assert len(paths)==2 and all(z.read(p)==(out/f'chart_{i}.png').read_bytes() for i,p in enumerate(paths,1))
    (out/'visual.json').write_text(json.dumps({'figures':count,'figure_json_parity':True,'exact_image_hash_parity':True,'plotly':plotly.__version__,'native_kaleido':False,'actual_sls_kernel':True,'figure_sha256':expected},indent=2))
if __name__=='__main__':
    import sys
    run(sys.argv[1])
