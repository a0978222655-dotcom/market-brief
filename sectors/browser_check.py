"""Run with Playwright and Chromium from a checkout with real data/sectors/radar.json."""
import os, json, threading
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
data=json.loads((root/'data/sectors/radar.json').read_text(encoding='utf-8'))
groups=[k for k in data['ranks'] if int(k)]
def zone(r):
    if r['rs'] is None or r['mom'] is None:return None
    if r['rs']>=0:return 'lead' if r['mom']>=0 else 'fade'
    return 'improve' if r['mom']>=0 else 'lag'

class Silent(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def check(p,w):
    errors=[]
    p.set_default_timeout(30000)
    p.on('pageerror',lambda err: errors.append(str(err)))
    p.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base) else r.abort())
    p.goto(base)
    def theme(value):
        assert p.get_attribute('html','data-theme')==value
        assert p.get_attribute('#appearance [aria-pressed=true]','data-mode')==value
        assert p.evaluate("""() => {
            const colors=[...document.querySelectorAll('#appearance button')].map(b=>getComputedStyle(b).backgroundColor)
            return colors.length===2 && colors[0]!==colors[1]
        }""")
    theme('light')
    p.click('#appearance [data-mode=dark]')
    theme('dark')
    p.click('#radar-tab')
    p.wait_for_selector('#appearance button')
    theme('dark')
    p.wait_for_selector('#app [data-act=more]')
    # Wait for the body to finish writing before testing an interrupted connection.
    p.evaluate("""() => {
        window.snapshotReady=false
        const verify=async()=>{
            const c=await caches.open('mb-radar-valid-v1')
            const res=await c.match(new URL('../data/sectors/radar.json',location.href).href)
            if(res && (await res.json()).status?.quoted>=1800)window.snapshotReady=true
            else setTimeout(verify,100)
        }
        verify()
    }""")
    p.wait_for_function('() => window.snapshotReady===true')
    # Exercise independent fallback if the browser evicts Cache Storage.
    if w==390:assert p.evaluate("caches.delete('mb-radar-valid-v1')")
    p.route('**/data/sectors/radar.json',lambda r:r.fulfill(status=200,json={}))
    p.reload()
    p.wait_for_selector('#app [data-act=more], #app .panel h2')
    assert '最後有效快照' in p.inner_text('#stamp'),(w,p.inner_text('#stamp'),p.inner_text('#app')[:100],errors)
    p.unroute('**/data/sectors/radar.json')
    p.click('[href="#meeting"]')
    p.wait_for_selector('#meetingNotes')
    assert p.locator('.meeting-part').count()==6
    assert data['status']['day'] in p.inner_text('#meetingNotes')
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,'meeting')
    p.click('[data-arg=meetingNotes]')
    p.wait_for_selector('#toast:not([hidden])')
    p.click('[href="#overview"].btn')
    p.click('[data-act=more]')
    p.select_option('[data-field=weight]','weighted')
    p.click('[data-act=copy]')
    p.wait_for_selector('#toast:not([hidden])')
    def go(key):
        p.click('#tabs [href="#'+key+'"]')
        p.wait_for_selector('#tabs [href="#'+key+'"].on')
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,key)
    go('heat')
    assert p.locator('a.tile').count()>=30
    for m in range(7):p.select_option('[data-field=mode]',str(m))
    p.locator('.tile[href="#heat/1"]').click()
    p.wait_for_selector('.tile[href*="symbol=2330"]')
    go('flow')
    p.wait_for_selector('#shiftNotes')
    p.click('a.inst-entry')
    p.wait_for_selector('[data-field=instKey]')
    end=data['days'].index(data['status']['flowDay']) if data['status'].get('flowDay') else -1
    for kind,side,days in [('f',1,3),('i',1,5),('both',1,2),('net',-1,3)]:
        p.select_option('[data-field=instKey]',kind)
        p.select_option('[data-field=instSide]',str(side))
        p.select_option('[data-field=instMin]',str(days))
        wanted=set()
        if end>=days-1:
            for k in groups:
                samples=data['history'][k][end-days+1:end+1]
                if all(x.get(t) is not None and x[t]*side>0 for x in samples for t in (['f','i'] if kind=='both' else [kind])):wanted.add(k)
        shown=p.locator('.insights table').first.locator('tbody a.group').evaluate_all("a=>a.map(e=>e.hash.slice(3))")
        assert set(shown)==wanted,(kind,side,set(shown)^wanted)
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,'institutions')
    p.select_option('[data-field=instGroup]','13')
    assert all(x=='#g/13' for x in p.locator('.insights table').last.locator('tbody a.group').evaluate_all("a=>a.map(e=>e.hash)")) if end==len(data['days'])-1 else True
    go('flow')
    p.wait_for_selector('#shiftNotes')
    for period in (1,5,20):
        p.click('[data-act=deskWindow][data-arg="'+str(period)+'"]')
        assert data['days'][-1-period] in p.inner_text('#shiftNotes')
        assert p.locator('.desk-side').count()==2
        assert p.locator('.desk-shift').count()<=6
    p.click('[href="#picks"]')
    p.wait_for_selector('#screenNotes')
    for mode in ('leaders','catching'):
        p.click('[data-act=pickMode][data-arg='+mode+']')
        expected=set()
        for k,x in data['stocks'].items():
            g=str(x['g'])
            if g not in groups or x.get('halt') or x.get('last')!=data['status']['day']:continue
            r=data['ranks'][g]
            if r['sample'][1]<max(3,r['n']*.6) or r['r'][1] is None or r['r'][0] is None:continue
            if data['bench'][1] is None or r['r'][1]<=max(0,data['bench'][1]):continue
            if x.get('vol',0)<=0 or x.get('price',0)<=x.get('ma5',float('inf')) or x.get('amt',0)<1e7 or x.get('vr',0)<1:continue
            if None in x['r'][:2]:continue
            delta=round(x['r'][1]-r['r'][1],5)
            if (delta>0 and x['r'][1]>0) if mode=='leaders' else (delta<=-3 and x['r'][0]>0):expected.add(k)
        got=set(p.locator('tbody tr td:first-child a').evaluate_all("a=>a.map(el=>new URL(el.href).searchParams.get('symbol'))"))
        assert expected==got,(mode,expected^got)
        if got:
            with p.expect_download() as f:p.click('[data-act=csv][data-arg=screen]')
            content=f.value.path().read_text(encoding='utf-8-sig')
            assert data['status']['day'] in content and len(content.splitlines())==len(got)+1
    p.locator('.desk-area details').first.locator('summary').click()
    p.select_option('[data-field=pickGap]','5')
    p.select_option('[data-field=pickVolume]','0')
    p.select_option('[data-field=pickAmount]','5000')
    p.select_option('[data-field=pickPeriod]','3')
    p.select_option('[data-field=pickScope]','all')
    p.select_option('[data-field=pickGroup]','13')
    p.wait_for_url('**/#picks/13')
    assert '光通訊' in p.inner_text('#screenNotes')
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,'picks')
    p.click('[data-act=resetPicks]')
    p.click('#after-close')
    p.wait_for_selector('.desk-times')
    assert '15:48' in p.inner_text('.desk-times')
    assert data['status']['day'] in p.inner_text('.desk-dates')
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,'close')
    for code in ['2330','3363']:
        p.fill('#settledQuery',code)
        assert data['stocks'][code]['n'] in p.inner_text('#settledResults')
        assert data['status']['day'] in p.inner_text('#settledResults')
        with p.expect_download() as f:p.click('[data-arg=settled]')
        assert code in f.value.path().read_text(encoding='utf-8-sig')
    p.fill('#settledQuery','')
    p.click('[data-act=checkSite]')
    p.wait_for_selector('#toast:not([hidden])')
    go('flow')
    p.wait_for_selector('svg')
    go('rotation')
    theme('dark')
    assert p.locator('.zone').count()==4
    assert 0<p.locator('.rot-line').count()<=12
    last={k:data['history'][k][-1] for k in groups}
    old={k:data['history'][k][-6] for k in groups}
    for category in ('lead','improve','lag','fade'):
        members=[k for k in groups if zone(last[k])==category]
        top=sorted([k for k in members if last[k]['amt'] is not None],key=lambda k:(-last[k]['amt'],int(k)))[:3]
        shown=p.locator('.zone.'+category+' .rot-line').evaluate_all("a=>a.map(e=>e.hash.slice(3))")
        assert shown==top,(w,category,shown,top)
        p.click('.zone-head[data-arg='+category+']')
        assert p.locator('.rot-list tbody tr').count()==len(members)
    for kind,rule in [('rise',lambda a,b:a['mom']<=0<b['mom']),
                      ('fall',lambda a,b:a['mom']>=0>b['mom']),
                      ('entered',lambda a,b:zone(a)!='lead' and zone(b)=='lead')]:
        expected={k for k in groups if zone(old[k]) and zone(last[k]) and rule(old[k],last[k])}
        p.click('[data-act=rotFilter][data-arg='+kind+']')
        shown=p.locator('.rot-list tbody .group').evaluate_all("a=>a.map(e=>e.hash.slice(3))")
        assert set(shown)==expected,(w,kind,shown,expected)
    p.click('[data-act=rotFilter][data-arg=all]')
    assert p.locator('.rot-list tbody tr').count()==8
    p.click('[data-act=rotMore]')
    assert p.locator('.rot-list tbody tr').count()==len(groups)
    p.click('[data-act=stepDay][data-arg="-1"]')
    prev=p.inner_text('.rot-time time')
    assert prev<data['days'][-1]
    with p.expect_download() as f:p.click('[data-act=csv][data-arg=rrg]')
    assert prev in f.value.suggested_filename
    assert all(prev in r for r in f.value.path().read_text(encoding='utf-8-sig').splitlines()[1:])
    p.click('[data-act=today]')
    assert p.inner_text('.rot-time time')==data['days'][-1]
    p.click('[data-act=rotMode][data-arg=chart]')
    assert p.locator('.rot-chart a circle').count()==5
    assert p.locator('.rot-list tbody tr').count()==5
    p.locator('[data-act=pinTrail]').first.click()
    assert p.locator('[data-act=pinTrail][aria-pressed=true]').count()==1
    p.click('[data-act=full]')
    p.select_option('[data-field=trail]','10')
    assert p.locator('.full .rot-chart').count()==1
    p.click('[data-act=full]')
    p.select_option('[data-field=rScope]','custom')
    p.check('[data-check="1"]')
    p.check('[data-check="2"]')
    assert p.locator('.rot-chart a circle').count()==2
    assert p.locator('.rot-list tbody tr').count()==2
    p.locator('[data-act=trace]').first.click()
    assert p.locator('.rot-chart a circle').count()==1
    p.select_option('[data-field=rScope]','custom')
    assert p.locator('[data-check]:checked').count()==2
    p.select_option('[data-field=rScope]','five')
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,'chart')
    p.click('[data-act=play]')
    p.wait_for_timeout(1150)
    assert p.inner_text('.rot-time time')<data['days'][-1]
    p.click('[data-act=today]')
    go('chain')
    p.select_option('[data-field=chain]','13')
    go('us')
    p.select_option('[data-field=us]','AMD')
    go('stocks')
    for c in ['2330','2303']:
        p.fill('[data-field=query]',c)
        p.click('[data-act=compare][data-arg="'+c+'"]')
    assert '同業比較 · 2' in p.inner_text('#app')
    with p.expect_download() as f:p.click('[data-act=csv][data-arg=compare]')
    assert '交易日' in f.value.path().read_text(encoding='utf-8-sig')
    go('watch')
    for name in ['2330','晶圓代工']:
        p.fill('#addWatch',name);p.click('[data-act=addWatch]')
    p.wait_for_selector('.alerts-panel')
    for kind in ['flow','volume','rotation','ma','all']:
        p.select_option('[data-field=watchKind]',kind)
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,'watch',kind)
        assert p.locator('.signal-row').count()<=2
    p.select_option('[data-field=watchVolume]','1.5')
    p.locator('textarea').first.fill('研究備註驗證')
    p.click('[data-act=move][data-arg="1|-1"]')
    p.reload()
    p.wait_for_selector('textarea')
    assert p.locator('textarea').last.input_value()=='研究備註驗證'
    with p.expect_download() as f:p.click('[data-act=backup]')
    raw=f.value.path().read_bytes()
    assert json.loads(raw)['lists'][0]['items'][1]['key']=='s2330'
    p.set_input_files('#backupFile',{'name':'test.json','mimeType':'application/json','buffer':raw})
    p.wait_for_selector('[data-field=list] option:nth-child(2)',state='attached')
    go('rotation')
    p.select_option('[data-field=rScope]','stars')
    assert p.locator('[data-act=pinTrail]').count()==1
    assert '晶圓代工' in p.inner_text('.rot-key')
    p.click('[data-act=rotMode][data-arg=board]')
    p.click('[data-act=rotFilter][data-arg=stars]')
    assert p.locator('.rot-list tbody tr').count()==1
    p.fill('#jump','2330')
    p.click('#matches a[href*="symbol=2330"]')
    p.wait_for_selector('#radar-context:not([hidden])')
    assert '台積電' in p.inner_text('#radar-context')
    assert '20MA' in p.text_content('#radar-context')
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,'stock')
    theme('dark')
    p.click('#appearance [data-mode=light]')
    p.reload()
    p.wait_for_selector('#appearance button')
    theme('light')
    assert not errors,errors
    print(w,'OK',flush=True)

with ThreadingHTTPServer(('127.0.0.1',0),partial(Silent,directory=str(root))) as server,sync_playwright() as pw:
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base='http://127.0.0.1:'+str(server.server_port)+'/'
    browser=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu','--no-zygote','--no-proxy-server'])
    for w in (1400,820,390):
        p=browser.new_page(viewport={'width':w,'height':850},has_touch=w<1000,service_workers='block')
        check(p,w)
        p.close()
    browser.close()
    server.shutdown()
