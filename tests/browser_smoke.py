"""CI browser regression checks at the actual project subpath."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import tempfile,shutil,threading,json,os
from urllib.parse import urlencode,parse_qs,urlsplit
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*args):pass
def main():
 cfg=json.loads((ROOT/'config.json').read_text());name=json.loads((ROOT/'tool.json').read_text())['id'];shots=ROOT/'browser-checks';shots.mkdir(exist_ok=True)
 with tempfile.TemporaryDirectory() as tmp:
  shutil.copytree(ROOT/'dist',Path(tmp)/name);server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=tmp));threading.Thread(target=server.serve_forever,daemon=True).start()
  try:
   with sync_playwright() as p:
    kwargs={'executable_path':os.environ['CHROMIUM_PATH']} if os.environ.get('CHROMIUM_PATH') else {}
    browser=p.chromium.launch(**kwargs);page=browser.new_page(viewport={'width':1280,'height':900});errors=[]
    page.route('**/carecompass/data/communities.json',lambda route:route.fulfill(json=[['BC','Langley'],['BC','FORT LANGLEY'],['SK',"Fort Qu'Appelle"],['SK','Fort Qu’Appelle'],['SK',"Qu'Appelle"]]))
    # Hold the module or its index while a visitor replaces the example.
    early=browser.new_page(viewport={'width':360,'height':800})
    early.route('https://**/*',lambda route:route.abort())
    for asset,params,province in [('app.mjs?v=answers2','',''),('data/search.json','',''),('data/search.json','?province=BC&query=old','BC')]:
     pending=[]
     pattern='**/'+asset
     early.route(pattern,lambda route:pending.append(route))
     with early.expect_request(pattern):
      early.goto(f'http://127.0.0.1:{server.server_port}/{name}/'+params,wait_until='commit')
     early.fill('#query','Iqaluit')
     assert early.is_visible('#query')
     pending[0].continue_()
     early.unroute(pattern)
     early.wait_for_selector('#loading',state='hidden')
     early.wait_for_selector('#results[aria-busy="false"]')
     assert early.input_value('#query')=='Iqaluit' and early.input_value('#province')==province
     if not province:
      assert 'Aqsarniit Ilinniarvik' in early.locator('#results').text_content()
     else:
      assert early.locator('#results .record').count()==0
    early.close()
    page.on('pageerror',lambda e:errors.append(str(e)));page.goto(f'http://127.0.0.1:{server.server_port}/{name}/');page.wait_for_selector('#loading',state='hidden',timeout=60000);page.wait_for_selector('#results[aria-busy="false"]');assert page.locator('#results .record').count()>0
    page.wait_for_selector('#care-link a')
    assert page.locator('#care-link a').get_attribute('href')=='https://coolcode.ca/carecompass/?province=BC&community=Langley'
    assert page.locator('#care-link a').get_attribute('referrerpolicy')=='no-referrer'
    page.set_viewport_size({'width':320,'height':760})
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    for city,province in [('Iqaluit','NU'),('Yellowknife','NT'),('Whitehorse','YT')]:
     page.fill('#query',city)
     page.wait_for_function('(code)=>document.querySelector("#results[aria-busy=false] .eyebrow")?.textContent.startsWith(code)',arg=province+' · ')
     assert page.input_value('#province')==''
     assert '202' in page.locator('#results .source-date').first.inner_text()
    page.fill('#query','C1A')
    page.wait_for_selector('#results[aria-busy="false"]')
    assert page.locator('#results .record').count()>0
    assert all(value.startswith('PE · ') for value in page.locator('#results .eyebrow').all_inner_texts())
    page.fill('#query','X0A')
    page.wait_for_selector('#results .empty')
    assert 'Nunavut' in page.inner_text('#results .empty')
    page.fill('#query','20 Nisutlin Drive')
    page.get_by_role('heading',name='Christ the King Elementary School').wait_for()
    page.goto(f'http://127.0.0.1:{server.server_port}/{name}/?query=Iqaluit')
    # Server-rendered Langley cards can be present before the shared query loads.
    page.wait_for_selector('#results[aria-busy="false"] .record')
    assert 'Aqsarniit Ilinniarvik' in page.locator('#results').text_content()
    assert page.input_value('#province')==''
    if not page.locator('#refine').evaluate('el=>el.open'):page.click('#refine summary')
    page.get_by_role('button',name='Langley schools').click()
    page.locator('#query').fill('Citadel High')
    assert page.locator('#care-link').is_hidden()
    page.locator('#query').press('Enter')
    assert page.locator('#result-count').evaluate('el=>document.activeElement===el')
    page.get_by_role('button',name='Search all covered provinces and territories with this text').click()
    page.get_by_role('heading',name='Citadel High',exact=True).wait_for()
    assert page.locator('#query').input_value()=='Citadel High'
    assert page.locator('#province').input_value()==''
    if not page.locator('#refine').evaluate('el=>el.open'):page.click('#refine summary')
    page.get_by_role('button',name='Langley schools').click()
    page.wait_for_selector('#results[aria-busy="false"]')
    page.set_viewport_size({'width':1280,'height':900})
    page.get_by_role('button',name='Add to shortlist').first.click();page.get_by_role('button',name='Compare shortlist').click();assert page.locator('#comparison table').count()==1
    page.locator('#query').fill('no-match-zzzzzzzzz');page.wait_for_selector('#results[aria-busy="false"]');assert '0 matching' in page.locator('#result-count').inner_text()
    page.locator('#presets button').first.click();page.wait_for_selector('#results[aria-busy="false"]');assert page.locator('#results .record').count()>0
    page.click('#send summary')
    with page.expect_download():page.locator('#export').click()
    page.locator('#query').fill('<img src=x onerror=alert(1)>');assert page.locator('#results img').count()==0
    page.locator('#presets button').first.click();page.wait_for_selector('#results[aria-busy="false"]');page.screenshot(path=str(shots/'desktop.png'),full_page=True)
    page.set_viewport_size({'width':390,'height':844});page.locator('#comparison').evaluate('(e)=>e.hidden=true');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.screenshot(path=str(shots/'mobile.png'),full_page=True);assert not errors,errors
    for width,button,province,community in [(1280,'Calgary schools','AB','Calgary'),(360,'Halifax schools','NS','Halifax'),(360,'Charlottetown schools','PE','Charlottetown'),(360,'Fredericton schools','NB','Fredericton'),(360,'Montréal schools','QC','Montréal'),(320,'Winnipeg schools','MB','Winnipeg'),(320,'Saskatoon schools','SK','Saskatoon'),(320,"St. John's schools",'NL',"St. John's")]:
     page.set_viewport_size({'width':width,'height':844})
     page.get_by_role('button',name=button).click()
     page.wait_for_selector('#results[aria-busy="false"]')
     assert page.locator('#province').input_value()==province
     if province in ('MB','SK','NL'):assert page.locator('#coverage-note').is_visible()
     assert page.locator('#community').input_value()==community
     assert page.locator('#results article').count()>0
     assert all(community in value for value in page.locator('#results .eyebrow').all_text_contents())
     assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    for province,city,school in [('YT','Whitehorse','Christ the King Elementary School'),('NT','Yellowknife','Mildred Hall Elementary School'),('NU','Iqaluit','Inuksuk High School')]:
     page.get_by_role('button',name=city+' schools').click()
     page.locator('#query').fill(school)
     page.get_by_role('heading',name=school,exact=True).wait_for()
     assert page.locator('#province').input_value()==province
     assert 'Historical' in page.locator('#coverage-note').inner_text()
     assert page.get_by_role('link',name='Current territorial directory').count()>=1
    page.get_by_role('button',name='Halifax schools').click()
    page.locator('#query').fill('B3H0A4')
    page.get_by_role('heading',name='Citadel High',exact=True).wait_for()
    page.locator('#province').select_option('PE')
    assert page.locator('#community').input_value()=='' and page.locator('#query').input_value()=='B3H0A4'
    page.goto(f'http://127.0.0.1:{server.server_port}/{name}/communities/pe-charlottetown/')
    page.get_by_role('link',name='Search these records').click()
    page.wait_for_selector('#results[aria-busy="false"]')
    assert page.locator('#province').input_value()=='PE' and page.locator('#community').input_value()=='Charlottetown'
    boundary_download=[]
    page.route('**/data/catchments.json',lambda route: boundary_download.append(route))
    with page.expect_request('**/data/catchments.json'):
     page.get_by_role('link',name='Check a catchment').click()
    assert page.locator('#coords').is_disabled() and page.locator('#address').is_disabled()
    assert page.get_by_role('button',name='Check coordinates').is_disabled()
    boundary_download[0].continue_()
    page.wait_for_selector('#map path')
    assert page.locator('#coords').is_enabled()
    assert 'Surrey City Centre Library' in page.locator('#selected-place').inner_text()
    assert page.locator('#matches article').count() >= 2
    requests=[]
    def geocoder(route):
     requests.append(route.request.url)
     route.fulfill(json={'features':[{'properties':{'fullAddress':'350 W Georgia St, Vancouver, BC','matchPrecision':'CIVIC_NUMBER','civicNumber':350,'localityName':'Vancouver'},'geometry':{'type':'Point','coordinates':[-123.1155571,49.2796992]}}]})
    page.route('https://geocoder.api.gov.bc.ca/**',geocoder)
    page.locator('#address').fill('350 W Georgia St, Vancouver')
    assert not requests
    page.get_by_role('button',name='Find address').click()
    page.get_by_role('button',name='350 W Georgia St, Vancouver, BC').click()
    assert page.locator('#map-district').input_value()=='Vancouver'
    assert len(requests)==1 and '350' not in page.url
    page.locator('#coords').fill('44.65, -63.57')
    page.get_by_role('button',name='Check coordinates').click()
    assert 'No published catchment' in page.locator('#catch-status').inner_text()
    page.get_by_role('button',name='Vancouver Central Library').click()
    assert page.locator('#matches article').count()>=2
    page.locator('#map').click(position={'x':110,'y':80})
    assert page.locator('#selected-place').inner_text()=='Selected map point'
    page.get_by_role('button',name='Vancouver Central Library').click()
    page.locator('#map-level').select_option('Secondary')
    assert 'secondary' in page.locator('#map-desc').text_content()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.screenshot(path=str(shots/'catchments-mobile.png'),full_page=True)
    page.set_viewport_size({'width':1280,'height':900});page.screenshot(path=str(shots/'catchments-desktop.png'),full_page=True)
    page.get_by_role('link',name='Vancouver Central Library',exact=True).click()
    assert page.locator('h1').inner_text()=='School catchments at Vancouver Central Library'
    base=f'http://127.0.0.1:{server.server_port}/{name}/'
    for width in (1280, 320):
     page.set_viewport_size({'width':width,'height':844})
     for folder in (Path(tmp)/name/'catchments').glob('*-elementary-*'):
      page.goto(base+'catchments/'+folder.name+'/')
      assert page.get_by_role('img',name='catchment').count()==1
      assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
      page.screenshot(path=str(shots/(folder.name+'-'+str(width)+'.png')),full_page=True)
      if width==320:
       number=page.locator('dl dd').nth(1).inner_text()
       school=page.locator('h1').inner_text().removesuffix(' catchment map')
       page.get_by_role('link',name='View in SchoolCompass').click()
       page.wait_for_selector('#results[aria-busy="false"] .record')
       assert number in page.url and school in page.locator('#results').inner_text()
    for width in [1280,360]:
     page.set_viewport_size({'width':width,'height':844})
     page.goto(base+'?province=BC&community=FORT+LANGLEY&unrelated=private')
     page.wait_for_selector('#results[aria-busy="false"] .record')
     assert page.input_value('#community')=='Fort Langley'
     assert page.is_hidden('#town-warning')
     assert all(v=='BC · Fort Langley' for v in page.locator('#results .eyebrow').all_text_contents())
     assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
     page.wait_for_selector('#care-link a')
     assert page.get_attribute('#care-link a','href')=='https://coolcode.ca/carecompass/?province=BC&community=FORT+LANGLEY'
     assert page.get_attribute('#care-link a','referrerpolicy')=='no-referrer'
     assert 'private' not in page.url
     page.goto(base+'?province=SK&community=Fort+Qu%27Appelle')
     page.wait_for_selector('#results[aria-busy="false"] .record')
     page.wait_for_selector('#care-link a')
     assert page.get_attribute('#care-link a','href')=='https://coolcode.ca/carecompass/?province=SK&community=Fort+Qu%27Appelle'
     assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    published=json.loads((ROOT/'dist/data/search.json').read_text())['records']
    for width,code,operator,key in [(1280,'ON','Toronto DSB','toronto'),(320,'NS','Cape Breton Victoria Regional Centre for Education','cape-breton')]:
     page.set_viewport_size({'width':width,'height':844})
     page.goto(base+'?'+urlencode({'province':code,'board':operator}))
     page.wait_for_selector('#results[aria-busy="false"] .record')
     count=sum(r['province']==code and r['operator']==operator for r in published)
     assert count>0 and page.inner_text('#result-count')==f'{count:,} matching schools'
     assert page.input_value('#board')==operator and operator in page.inner_text('#board-name')
     assert page.input_value('#query')==''
     assert page.get_attribute('#powerschool-link a','href')=='https://coolcode.ca/breachledger/cases/powerschool/?board='+key
     assert page.get_attribute('#powerschool-link a','referrerpolicy')=='no-referrer'
     assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
     assert parse_qs(urlsplit(page.url).query)=={'province':[code],'board':[operator]}
     page.fill('#query','nonmatching-private-example')
     page.wait_for_selector('#results .empty')
     assert page.is_hidden('#powerschool-link') and page.input_value('#board')==operator
     page.fill('#query','')
     page.wait_for_selector('#powerschool-link a')
     page.click('#refine summary')
     page.select_option('#board','')
     assert 'board=' not in page.url and page.is_hidden('#powerschool-link')
     page.select_option('#board',operator)
     page.click('#reset')
     assert page.input_value('#board')=='' and 'board=' not in page.url and page.is_hidden('#board-name')
    for value in ['ON&board=Toronto','NS&board=Toronto+DSB','ON&board=Toronto+DSB&board=Toronto+CDSB']:
     page.goto(base+'?province='+value)
     page.wait_for_selector('#board-warning')
     page.wait_for_selector('#results .empty')
     assert page.is_hidden('#powerschool-link') and page.is_disabled('#export') and page.is_disabled('#share')
    page.select_option('#board','Toronto CDSB')
    page.wait_for_selector('#results .record')
    assert page.is_hidden('#board-warning') and page.is_enabled('#export') and page.is_hidden('#powerschool-link')
    for value in ['BC&community=Fort+Lang','ON&community=FORT+LANGLEY','BC&community=V1A+2B3']:
     page.goto(base+'?province='+value)
     page.wait_for_selector('#town-warning')
     assert not page.input_value('#community') and page.is_hidden('#care-link')
     assert page.locator('#results .record').count()==0
     assert page.is_disabled('#export') and page.is_disabled('#share')
     assert 'V1A' not in page.url
    page.select_option('#community','Langley')
    page.wait_for_selector('#results .record')
    assert page.is_hidden('#town-warning') and page.is_enabled('#export')
    for width in [320,390,1366]:
     page.set_viewport_size({'width':width,'height':844})
     page.goto(base)
     page.wait_for_selector('#results[aria-busy="false"] .record')
     page.fill('#query','A B Lucas Secondary School')
     grade=page.locator('#results .record .lead-facts dd').first
     page.locator('#results .record:has-text("A B Lucas Secondary School")').first.wait_for()
     assert grade.is_visible() and grade.bounding_box()['y']<750
     page.get_by_role('link',name='Link to school').first.click()
     page.wait_for_selector('#results[aria-busy="false"] .record')
     assert 'A B Lucas Secondary School' in page.inner_text('#results')
     assert page.locator('#results h3').first.bounding_box()['y']<280
     page.locator('#results summary').first.click()
     assert page.locator('#results details dl').first.is_visible()
     assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    short=next(r for r in published if r['id']=='nl-schools-4')
    for flag in ('','&exact=1'):
     page.goto(base+'?province=NL&query=nl-schools-4'+flag+'#results')
     page.wait_for_selector('#results[aria-busy="false"] .record')
     assert page.locator('#results h3').all_inner_texts()==[short['name']]
     page.fill('#query','nl-schools-40')
     page.wait_for_selector('#results[aria-busy="false"] .record')
     assert 'exact=' not in page.evaluate('location.search')
    assert not errors,errors;browser.close()
   print('Passed browser search, shortlist, comparison, CSV, safe rendering and mobile checks')
  finally:server.shutdown()
if __name__=='__main__':main()
