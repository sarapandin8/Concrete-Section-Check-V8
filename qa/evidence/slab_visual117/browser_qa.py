import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1600,'height':1050},device_scale_factor=1)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.set_content(Path(sys.argv[1]).read_text(),wait_until='load');page.wait_for_function("document.querySelectorAll('.js-plotly-plot').length===2 && document.querySelector('#plan .scatterlayer .trace:last-child .point') !== null")
 index=page.evaluate("document.getElementById('plan').data.find(t=>t.name==='Inspect element').customdata.findIndex(p=>p[2]===window.qaElement)")
 point=page.locator('#plan .scatterlayer .trace').last.locator('.point').nth(index)
 print('point count',page.locator('#plan .scatterlayer .trace').last.locator('.point').count())
 bb=point.bounding_box();page.mouse.click(bb['x']+bb['width']/2,bb['y']+bb['height']/2);page.wait_for_timeout(500)
 picked=page.evaluate('window.pick');print('selection',picked);print('errors',errors);print('plots',page.locator('.js-plotly-plot').count());assert picked and picked[0][0]=='SLAB.VISUAL117' and picked[0][2]==page.evaluate('window.qaElement') and not errors
 page.mouse.move(10,10);page.wait_for_timeout(200)
 page.screenshot(path=sys.argv[2],full_page=True);browser.close()
