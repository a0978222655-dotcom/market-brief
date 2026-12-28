"""Run with Playwright and Chromium from a checkout with real data/sectors/radar.json."""
import os, json, threading
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
class Silent(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def check(p,w):
    errors=[]
    p.set_default_timeout(5500)
    p.on('pageerror',lambda err: errors.append(str(err)))
    p.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base) else r.abort())
    p.goto(base)
    p.click('#radar-tab')
    p.wait_for_selector('#app [data-act=more]')
    p.wait_for_function("caches.open('mb-radar-valid-v1').then(c=>c.keys()).then(r=>r.length>0)")
    p.route('**/data/sectors/radar.json',lambda r:r.fulfill(status=200,json={}))
    p.reload()
    p.wait_for_selector('#app [data-act=more]')
    assert '最後有效快照' in p.inner_text('#stamp')
    p.unroute('**/data/sectors/radar.json')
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
    p.wait_for_selector('svg')
    go('rotation')
    assert p.locator('.chart circle').count()>0
    p.click('[data-act=play]')
    p.wait_for_timeout(1150)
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
    p.fill('#jump','2330')
    p.click('#matches a[href*="symbol=2330"]')
    p.wait_for_selector('#radar-context:not([hidden])')
    assert '台積電' in p.inner_text('#radar-context')
    assert '20MA' in p.text_content('#radar-context')
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,'stock')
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
