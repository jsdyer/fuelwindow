"""Exercise the built application at its project subpath in Chromium."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json,os,shutil,tempfile,threading
from playwright.sync_api import sync_playwright
from browser_detour import check_detour
ROOT=Path(__file__).resolve().parents[1]
class QuietHandler(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
def check_nsw(browser,base):
 from decimal import Decimal, ROUND_HALF_UP
 doc=json.loads((ROOT/'web/data/nsw.json').read_text())
 regular={station['code']:Decimal(str(price['cents'])) for station in doc['stations']
          for price in station['prices'] if price['fuel']=='U91'}
 assert len(regular)>=2
 errors=[]
 for width in (320,1280):
  page=browser.new_page(viewport={'width':width,'height':950})
  page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(base+'nsw/?q=2150&fuel=U91')
  page.locator('#station-a').wait_for()
  assert page.locator('#q').input_value()=='2150'
  assert page.locator('#fuel').input_value()=='U91'
  assert 'UTC' in page.locator('#checked').inner_text()
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
  page.locator('#all').click()
  assert page.locator('#station-a option').count()==len(regular)
  a,b=[page.locator('#station-'+side).input_value() for side in ('a','b')]
  assert a!=b and regular[a]==min(regular.values())
  for litres in ['45','50','33.75']:
   page.locator('#litres').fill(litres)
   totals=[(regular[s]*Decimal(litres)/100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP) for s in (a,b)]
   for side,total in zip(('a','b'),totals):
    assert page.locator('#fill-'+side).inner_text()==f'A${total:,.2f}'
   assert page.locator('#gap').inner_text()==f'A${abs(totals[1]-totals[0]):,.2f}'
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
  page.locator('#q').fill('NOT-A-PLACE-QZQZ')
  assert page.locator('#empty').is_visible() and not page.locator('#comparison').is_visible()
  page.route('**/api-health.json*',lambda route:route.fulfill(json=[
   {'key':k,'status':'rejected'} for k in ['NSW_FUEL_API_KEY','NSW_FUEL_API_SECRET']]))
  page.reload()
  page.locator('#warning').wait_for()
  assert 'last verified edition' in page.locator('#warning').inner_text()
  assert page.locator('#station-a').is_visible()
  page.close()
 assert not errors,errors

def main():
 snapshot=json.loads((ROOT/'web/data/prices.json').read_text());prices=[r for source in snapshot['sources'] for r in source['prices']];regular=next(r for r in prices if r['id']=='ns-zone1-regular-self')
 screenshots=ROOT/'browser-checks';screenshots.mkdir(exist_ok=True)
 with tempfile.TemporaryDirectory() as temporary:
  shutil.copytree(ROOT/'dist',Path(temporary)/'fuelwindow')
  server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=temporary));threading.Thread(target=server.serve_forever,daemon=True).start()
  try:
   with sync_playwright() as p:
    options={}
    executable=os.environ.get('CHROMIUM_PATH')
    if executable:options['executable_path']=executable
    browser=p.chromium.launch(**options)
    page=browser.new_page(viewport={'width':1280,'height':1000});errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(f'http://127.0.0.1:{server.server_port}/fuelwindow/')
    page.locator('#prices tr').first.wait_for()
    assert page.locator('#prices tr').count()==len(prices)
    page.locator('#price').select_option(regular['id'])
    assert f"{regular['min']:.1f}" in page.locator('#price-range').inner_text()
    assert page.locator('#price-range small').all_text_contents()==['Minimum','Maximum']
    assert page.locator('#price-range em').all_text_contents()==['¢/L','¢/L']
    assert page.locator('link[rel="icon"]').get_attribute('href')=='./pump.svg'
    page.locator('#litres').fill('50');page.locator('#distance').fill('250');page.locator('#consumption').fill('8')
    assert f"${regular['min']*50/100:,.2f}" in page.locator('#fill').inner_text()
    assert f"${regular['min']*20/100:,.2f}" in page.locator('#trip').inner_text()
    page.locator('#price').select_option('pei-island-furnace-delivery')
    assert page.locator('#price-range small').all_text_contents()==['Up to']
    assert not page.locator('#trip-card').is_visible()
    assert 'maximum' in page.locator('#price-label').inner_text()
    page.locator('#plan-name').fill('<img src=x onerror=alert(1)>')
    page.locator('#save').click();assert page.locator('#saved article').count()==1
    assert page.locator('img').count()==0
    page.reload();page.locator('#saved article').wait_for();assert 'Price edition' in page.locator('#saved').inner_text()
    with page.expect_download() as event:page.locator('#export').click()
    path=Path(temporary)/'plans.json';event.value.save_as(path)
    exported=json.loads(path.read_text());assert exported['plans'][0]['price']['min'] is None
    page.locator('#clear').click();assert page.locator('#saved article').count()==0
    page.locator('#import').set_input_files(str(path));page.locator('#saved article').wait_for()
    # Heating oil stays out of the trip comparison.
    assert page.locator('#pick-a option').count()==1
    page.locator('#price-type').select_option('manual')
    assert '2 L less and costs $3.00 less' in page.locator('#vehicle-gap').inner_text()
    page.locator('#price').select_option(regular['id'])
    for name,rate in [('Compact',6),('Van',8)]:
     page.locator('#plan-name').fill(name)
     page.locator('#consumption').fill(str(rate))
     page.locator('#save').click()
    page.locator('#pick-a').select_option('0')
    page.locator('#pick-b').select_option('1')
    assert page.locator('#rate-a').evaluate('e=>e.readOnly')
    assert '2 L less and costs $3.00 less' in page.locator('#vehicle-gap').inner_text()
    page.locator('#vehicle-grade').select_option('diesel')
    assert page.locator('#vehicle-totals').is_hidden()
    page.locator('#price-type').select_option('saved')
    assert regular['effective_date'] in page.locator('#price-note').inner_text()
    assert page.locator('#vehicle-totals').is_visible()
    page.locator('#price-type').select_option('city')
    page.locator('#vehicle-city option').first.wait_for(state='attached')
    assert 'Statistics Canada' in page.locator('#price-note').inner_text()
    page.locator('#price-type').select_option('regulated')
    page.locator('#filter').fill('Zone 6');assert page.locator('#prices tr').count()==2
    page.locator('#litres').fill('-1');assert page.locator('#save').is_disabled()
    page.locator('#litres').fill('50')
    page.screenshot(path=str(screenshots/'desktop.png'),full_page=True)
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    page.screenshot(path=str(screenshots/'mobile.png'),full_page=True)
    page.set_viewport_size({'width':320,'height':720})
    page.locator('#prices button').first.focus()
    page.keyboard.press('Enter')
    assert page.locator('#price').evaluate('e=>e===document.activeElement')
    assert page.locator('#prices .chosen').count()==1
    assert page.locator('#prices').evaluate('e=>e.scrollWidth<=e.closest(".table-wrap").clientWidth')
    assert page.locator('.board').bounding_box()['y']<page.locator('#litres').bounding_box()['y']
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    assert not errors,errors
    # An opt-in link resolves only public IDs. A bad link cannot leave old results on screen.
    pair_page=browser.new_page(viewport={'width':320,'height':720})
    pair_page.route('**/carbench/data/index.json',lambda r: r.fulfill(json={'capturedAt':'2026-12-02','years':[{'year':2025}]}))
    rated=[{'year':2025,'kind':'fuel','fuel':'X','make':'Example','model':name,'id':key,'combined':rate}
           for name,key,rate in [('First','a'*16,7.4),('Second','b'*16,5.6)]]
    pair_page.route('**/carbench/data/vehicles-2025.json',lambda r: r.fulfill(json=rated))
    pair_url=f'http://127.0.0.1:{server.server_port}/fuelwindow/#cars=2025.aaaaaaaaaaaaaaaa,2025.bbbbbbbbbbbbbbbb'
    pair_page.goto(pair_url)
    pair_page.locator('#ratings-status').filter(has_text='2026-12-02').wait_for()
    pair_page.locator('#vehicle-km').fill('250')
    assert '4.5 L' in pair_page.locator('#vehicle-gap').inner_text()
    assert pair_page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    pair_page.goto(pair_url.replace('bbbbbbbbbbbbbbbb','cccccccccccccccc'))
    pair_page.locator('#ratings-status').filter(has_text='Could not verify').wait_for()
    assert pair_page.locator('#vehicle-totals').is_hidden()
    # Exercise the direct search landing page in a fresh browser context.
    case_page = browser.new_page(viewport={'width': 390, 'height': 844})
    case_page.route('https://**/*', lambda route: route.abort())
    case_page.goto(f'http://127.0.0.1:{server.server_port}/fuelwindow/pei-fill-up.html')
    case_page.wait_for_function("() => {const q=s=>document.querySelector(s);return q('#price').value==='pei-island-regular-self' && q('#litres').value==='45';}")
    assert case_page.locator('link[rel="canonical"]').get_attribute('href') == 'https://coolcode.ca/fuelwindow/pei-fill-up.html'
    assert case_page.locator('h1').inner_text() in case_page.title()
    assert case_page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    city_url=f'http://127.0.0.1:{server.server_port}/fuelwindow/city-trip-cost.html'
    cities=json.loads((ROOT/'web/data/city-prices.json').read_text())
    published=[c for c in cities['cities'] if cities['edition'] in c['prices']]
    city=browser.new_page(viewport={'width':320,'height':720})
    city.goto(city_url)
    city.locator('#trip-form').wait_for()
    assert city.locator('#first-city option').count()==len(published)
    city.locator('#km').fill('6000')
    city.locator('#efficiency').fill('8')
    for selector, area in [('#first-city',published[0]),('#second-city',published[1])]:
     city.locator(selector).select_option(area['id'])
    assert '480 L' in city.locator('#fuel-used').inner_text()
    for i in (0,1):
     assert f"${480*published[i]['prices'][cities['edition']]/100:,.2f}"==city.locator('#trip-options strong').nth(i).inner_text()
    city.locator('#km').fill('')
    assert city.locator('#trip-options strong').count()==0
    assert city.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert city.evaluate('localStorage.length')==0
    offline=browser.new_page(java_script_enabled=False)
    offline.goto(city_url)
    assert offline.locator('tbody tr').count()==len(published)
    assert offline.locator('a[href*="pid=1810000101"]').is_visible()
    assert offline.locator('link[rel="canonical"]').get_attribute('href')=='https://coolcode.ca/fuelwindow/city-trip-cost.html'
    archive=json.loads((ROOT/'web/data/nl-gas-history.json').read_text())
    historical=city_url.rsplit('/',1)[0]+'/results/newfoundland-labrador-gas-price-history/'
    city.goto(historical)
    first=min(archive['editions'])
    city.locator('#edition').select_option(first)
    assert first in city.locator('#table-date').inner_text()
    assert f"{archive['editions'][first][0]:.1f}" in city.locator('#zone-prices tr').first.inner_text()
    assert 'Unavailable' in city.locator('#zone-prices').inner_text()
    assert city.evaluate('document.documentElement.scrollWidth <= innerWidth')
    city.goto(city_url.rsplit('/',1)[0]+'/results/new-brunswick-gas-diesel-prices/')
    city.get_by_role('link',name='Change the fill size or trip distance').click()
    city.locator('#prices tr').first.wait_for()
    assert city.locator('#price').input_value()=='nb-standard-regular-self'
    assert 'Up to' in city.locator('#fill').inner_text()
    check_detour(browser, f'http://127.0.0.1:{server.server_port}/fuelwindow/')
    check_nsw(browser, f'http://127.0.0.1:{server.server_port}/fuelwindow/')
    browser.close()
   print('Browser checks passed: subpath, source data, calculations, safe saved plans, reload, JSON export/import, mobile layout, monthly city trip estimates and the no-JavaScript price table')
  finally:server.shutdown()
if __name__=='__main__':main()
