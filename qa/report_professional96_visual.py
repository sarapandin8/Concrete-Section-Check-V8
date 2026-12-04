"""Independent Chromium plot / Word layout QA, not a native Kaleido/AppTest."""
from pathlib import Path
from unittest.mock import patch
import base64
import json
import pandas as pd
import plotly
from playwright.sync_api import sync_playwright
from concrete_pmm_pro.reporting.workflow_figures import beam, utilization
from concrete_pmm_pro.reporting.bg40_figures import actions_from_rows
from concrete_pmm_pro.reporting.span_figures import prepare_span_figure
from concrete_pmm_pro.reporting.bg40_word import build_bg40_word_report, build_evidence_zip
from tests.test_report_professional96 import source, SPEC
from tests.test_report_recovery95 import fixture_report


def main(out):
    out.mkdir(parents=True,exist_ok=True)
    rows=source(); rows=pd.concat([rows,rows.iloc[[1]].assign(**{'Demand kN':155.,'D/C value':.517})],ignore_index=True)
    state={'beam_girder_system_settings':{'span_length_m':10}}
    spec={**SPEC,'caption':'Hypothetical QA only. Absolute shear demand and resistance; source Max and Min bounds remain separate.'}
    spec2={'kind':'workflow82','plot':'beam','title':'Combined shear and torsion utilization','plot_check':'Shear + Torsion','caption':'Hypothetical QA only. Stored component ratios; no new strength calculation.'}
    spec3={'kind':'actions','title':'Imported ULS actions','caption':'Hypothetical QA only. Signed source actions.'}
    a=rows.rename(columns={'Case':'Case Name','Demand kN':'Vuy'}); a=a.assign(Mux=a.Vuy*2,Tu=a.Vuy/10,Nu=a.Vuy*3)
    specs=[spec,spec2,spec3]
    figures=[prepare_span_figure(beam(rows,spec),state,spec),prepare_span_figure(utilization(rows,spec2['title'],beam_stations=True),state,spec2),prepare_span_figure(actions_from_rows(a,'QA girder'),state,spec3)]
    js=Path(plotly.__file__).parent/'package_data'/'plotly.min.js'
    count=0
    def renderer(fig,**kwargs):
        nonlocal count
        count+=1
        payload=json.loads(fig.to_json())
        page.evaluate('async p => {await Plotly.newPlot("chart",p.data,p.layout,{staticPlot:true});}',payload)
        url=page.evaluate('async () => await Plotly.toImage("chart",{format:"png",scale:1.5})')
        blob=base64.b64decode(url.split(',')[1]); (out/f'chart_{count}.png').write_bytes(blob)
        return blob,[]
    report,_=fixture_report(); report.chapters[0].figures=specs
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':1600,'height':1200})
        page.set_content('<html><body><div id="chart"></div></body></html>');page.add_script_tag(path=str(js))
        with patch('concrete_pmm_pro.reporting.bg40_word.source_signature',return_value='qa-only'),patch('concrete_pmm_pro.reporting.bg40_word.build_report_figure',side_effect=figures),patch('concrete_pmm_pro.reporting.bg40_word.plotly_figure_to_png_bytes',side_effect=renderer):
            blob=build_bg40_word_report(report,{},compact=True)
        browser.close()
    (out/'QA_Layout_Example.docx').write_bytes(blob)
    evidence=build_evidence_zip(report,blob)
    from zipfile import ZipFile
    from io import BytesIO
    with ZipFile(BytesIO(evidence)) as z:
        embedded=[p for p in z.namelist() if p.startswith('figures/')]
        assert len(embedded)==3 and all(z.read(p)==(out/f'chart_{i}.png').read_bytes() for i,p in enumerate(embedded,1))
    (out/'visual_qa.json').write_text(json.dumps({'fixture':'synthetic report data; not a project design','plotly_version':plotly.__version__,'native_kaleido':False,'app_test':False,'rendered_figures':count,'exact_embedded_image_parity':True},indent=2))

if __name__=='__main__':
    import sys
    main(Path(sys.argv[1]))
