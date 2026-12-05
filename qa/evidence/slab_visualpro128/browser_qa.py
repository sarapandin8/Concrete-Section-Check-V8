from pathlib import Path
from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1500,'height':1150},device_scale_factor=1)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content(Path(sys.argv[1]).read_text(),wait_until='load')
    page.wait_for_function("document.querySelectorAll('.js-plotly-plot').length===6 && [...document.querySelectorAll('.js-plotly-plot')].every(p=>p._fullLayout)")
    n=page.evaluate("[...document.querySelectorAll('.js-plotly-plot')].map(p=>({traces:p.data.length,isolines:p.data.filter(t=>t.name?.startsWith('Isoline')).length,meta:p.layout.meta}))")
    assert n[0]['meta']['shared_maximum']==n[1]['meta']['shared_maximum']
    assert all(x['isolines']>0 for x in n[:2]) and not errors
    print('plots',len(n),'isolines',[x['isolines'] for x in n],'JS errors',errors)
    page.screenshot(path=sys.argv[2],full_page=True);browser.close()
