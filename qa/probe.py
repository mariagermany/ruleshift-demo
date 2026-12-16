from playwright.sync_api import sync_playwright
from pathlib import Path
import os,sys, json, threading, http.server, functools, tempfile
base = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent.parent
CHROME = os.environ.get('BROWSER_BIN')
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(H,directory=str(base)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:%s/'%server.server_port
def tab(browser,ctx=None):
    c=ctx or browser.new_context(viewport={'width':390,'height':844},permissions=['clipboard-write','clipboard-read'])
    p=c.new_page()
    p.on('pageerror',lambda e:print('PAGE ERR',str(e),flush=True))
    p.on('dialog',lambda d:d.accept())
    p.set_default_timeout(7000)
    p.goto(url)
    return p
def api(p):
    return (p.locator, lambda s:p.locator(s).first.click(),lambda s,v:p.locator(s).first.fill(v),lambda s:p.locator(s).first.text_content(),lambda:p.evaluate("JSON.parse(localStorage.getItem('ruleshift_public_demo_kb_v1'))"))
if __name__=='__main__':
  with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=CHROME)
    print('browser =',b.version, flush=True)
    p=tab(b);l,click,fill,t,st=api(p)
    click('#analyze'); click('#passport-0');click('[data-pass-demo]');fill('#transition-0','')
    print('After unsaved transition edit Draft disabled?',l('[data-shift]').first.is_disabled(), 'Gate text:',t('#shift-gate-0'),flush=True)
    if l('[data-shift]').first.is_enabled():
      click('[data-shift]'); print('UNSAVED draft copy enabled',l('#shift-copy').is_enabled(),l('#shift-text').input_value()[:240],flush=True);l('#shift-close').click() if l('#shift-draft').is_visible() else None
    p.reload();fill('#new-policy','Самостоятельная отмена оплаченного заказа доступна в течение 10 минут после оплаты.')
    if l('[data-shift]').count() and l('[data-shift]').first.is_enabled():
      click('[data-shift]'); print('Changed policy, old draft copy enabled',l('#shift-copy').is_enabled(),l('#shift-text').input_value()[:240],flush=True);l('#shift-close').click() if l('#shift-draft').is_visible() else None
    p.reload();click('#passport-0');fill('#scope-0','Только вымышленный заказ');click('[data-status=outdated]');print('Unsaved scope after review:',l('#scope-0').input_value(), flush=True)
    p2=tab(b,p.context);click('[data-view=documents]');fill('#doc-title','Пробная запись');fill('#doc-body','Вымышленный текст.');click('#add-document')
    n=len(st()['documents']);p2.locator('[data-status=dismissed]').first.click();print('Two-tab document before and after second tab review',n,len(st()['documents']),flush=True)
    p3=tab(b);l,click,fill,t,st=api(p3)
    click('#unified-start summary');click('[data-queue-demo=L]');click('#analyze');click('[data-status=outdated]');click('[data-queue-index]');click('#queue-save');click('#queue-close');l('.secondary-nav summary').click() if not l('[data-view=about]').is_visible() else None;click('[data-view=about]');click('#reset-data');p3.reload();print('Reset all, queue',t('#queue-count'),flush=True)
    b.close()
