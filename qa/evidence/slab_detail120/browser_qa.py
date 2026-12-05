import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'],headless=True)
    page=browser.new_page(viewport={'width':1360,'height':850});errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content(Path(sys.argv[1]).read_text(),wait_until='domcontentloaded',timeout=10000)
    page.wait_for_function("document.querySelector('.js-plotly-plot')?._fullLayout !== undefined",timeout=10000)
    page.wait_for_selector('.scatterlayer .trace',state='attached',timeout=10000)
    page.wait_for_function("document.querySelectorAll('.scatterlayer .trace .js-line').length === 3",timeout=10000)
    print('Traces:',page.locator('.scatterlayer .trace').count(),'JS errors:',errors)
    assert page.locator('.scatterlayer .trace').count()==3 and not errors
    page.locator(".js-plotly-plot").screenshot(path=sys.argv[2]);browser.close()
