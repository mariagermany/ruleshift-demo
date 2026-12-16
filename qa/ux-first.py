"""RuleShift UX-1 browser acceptance. Usage: python qa/ux-first.py ."""
import functools, http.server, json, os, re, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

base=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent.parent
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_): pass
server=http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet,directory=str(base)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:%s/'%server.server_port
selectors={'first':'#analyze','memo':'#shift-draft','heading':'#result-heading'}
NAV=['Памятка','Инструкции','Апелляции']
checks=[]
problems=[]
seen=set()

def report(tag,ok,*details):
    row={'id':tag,'pass':bool(ok),'details':details}
    checks.append(row)
    print(('PASS' if ok else 'FAIL'),tag,*details,flush=True)

def run(tag, test):
    try: test()
    except Exception as exc:
        if not any(r['id']==tag for r in checks): report(tag, False, str(exc).replace('\n',' ')[:450])
    else:
        if not any(r['id']==tag for r in checks): report(tag,True)

def button(page, index=0): return page.locator('[data-shift="%s"]'%index)
def field(page,key,index=0): return page.locator('form[data-passport="%s"] [name="%s"]'%(index,key))
def modal_closed(page): return not page.locator(selectors['memo']).is_visible() and not page.locator('#shift-copy').is_visible()
def store(page): return page.evaluate("JSON.parse(localStorage.getItem('ruleshift_public_demo_kb_v1'))")
def width(page): return page.evaluate('document.documentElement.scrollWidth')
def focus_name(page): return page.evaluate("document.activeElement.name")
def nav(page): return page.locator('nav.primary-nav')
def nav_labels(page): return [text.strip() for text in nav(page).locator('a,button').all_inner_texts()]

def add_page(context):
    page=context.new_page()
    page.set_default_timeout(2500)
    page.on('pageerror',lambda err: problems.append(str(err)))
    page.on('request',lambda req: seen.add(req.url))
    page.goto(url)
    return page

def measured(browser,w,h):
    c=browser.new_context(viewport={'width':w,'height':h},has_touch=w<500,reduced_motion='reduce')
    p=add_page(c); l=p.locator; tag=str(w)
    cta=l('#analyze').bounding_box()
    def wholly_visible(r):
        return r and r['x']>=0 and r['y']>=0 and r['x']+r['width']<=w+.1 and r['y']+r['height']<=h+.1
    report(tag+'-first-cta-fully-visible',wholly_visible(cta),{'top':round(cta['y'],1),'height':round(cta['height'],1),'shown':round(max(0,min(h,cta['y']+cta['height'])-max(0,cta['y'])),1)})
    report(tag+'-touch-cta-at-least-44',cta['height']>=44,round(cta['height'],1))
    report(tag+'-one-primary-start',l('#shift-start .primary:visible').count()==1)
    report(tag+'-no-overflow-main',width(p)==w,width(p))
    report(tag+'-main-navigation',nav_labels(p)==NAV,nav_labels(p))
    focused=[]
    first_control=None
    for i in range(9):
        p.keyboard.press('Tab')
        current=p.evaluate('({id:document.activeElement.id,text:document.activeElement.innerText.trim(),insidePrimary:!!document.activeElement.closest(".primary-nav")})')
        focused.append(current['id'] or current['text'])
        if current['id']=='analyze':
             first_control=i+1;break
    # The three top-level routes must precede optional controls; the next step is reached within six tabs.
    report(tag+'-primary-keyboard-path',first_control is not None and first_control<=6 and [x for x in focused if x in NAV][:3]==NAV,focused)
    if first_control is not None: p.keyboard.press('Enter')
    else: l('#analyze').click()
    expect(l(selectors['heading'])).to_be_visible()
    head=l(selectors['heading']).bounding_box()
    b=button(p).bounding_box()
    gap=round(b['y']-head['y'],1)
    report(tag+'-result-action-close-and-visible',0<=gap<=140 and wholly_visible(b),{'gap':gap,'y':round(b['y'],1),'height':round(b['height'],1)})
    report(tag+'-result-heading-focus',p.evaluate('document.activeElement.id')=='result-heading')
    report(tag+'-one-primary-result-action',l('.change-card').first.locator('[data-shift]:visible').count()==1)
    report(tag+'-result-no-overflow',width(p)==w,width(p))
    p.goto(url+'appeals.html')
    report(tag+'-no-overflow-appeals',width(p)==w,width(p))
    report(tag+'-appeals-navigation',nav_labels(p)==NAV,nav_labels(p))
    c.close()

def touch_flow(browser):
    c=browser.new_context(viewport={'width':320,'height':568},has_touch=True,reduced_motion='reduce')
    p=add_page(c); l=p.locator
    try:
        l('#analyze').tap()
        expect(button(p)).to_have_text('Уточнить дату и время')
        button(p).tap()
        assert modal_closed(p) and focus_name(p)=='effective'
        l('[data-pass-demo]').tap()
        expect(button(p)).to_have_text('Открыть памятку')
        button(p).tap()
        expect(l('#shift-draft')).to_be_visible(); expect(l('#shift-copy')).to_be_enabled()
        l('#shift-close').tap()
        assert modal_closed(p)
    finally:
        c.close()

def main_navigation(browser):
    c=browser.new_context(viewport={'width':390,'height':844},reduced_motion='reduce')
    p=add_page(c); l=p.locator
    choose=lambda name:nav(p).get_by_text(name,exact=True).click()
    current=lambda:nav(p).locator('[aria-current=page]').all_inner_texts()
    run('go-to-instructions',lambda:[choose('Инструкции'),expect(l('#view-documents')).to_be_visible(),expect(nav(p).get_by_text('Инструкции',exact=True)).to_have_attribute('aria-current','page')])
    run('go-back-to-memo',lambda:[choose('Памятка'),expect(l('#analyze')).to_be_visible(),expect(nav(p).get_by_text('Памятка',exact=True)).to_have_attribute('aria-current','page')])
    run('go-to-appeals-and-back-to-instructions',lambda:[choose('Апелляции'),expect(l('#appeal-form')).to_be_visible(),expect(nav(p).get_by_text('Апелляции',exact=True)).to_have_attribute('aria-current','page'),choose('Инструкции'),expect(l('#view-documents')).to_be_visible(),expect(nav(p).get_by_text('Инструкции',exact=True)).to_have_attribute('aria-current','page')])
    def secondary():
        assert not l('#role').is_visible()
        l('.secondary-nav summary').click()
        expect(l('#role')).to_be_visible()
        l('[data-view=metrics]').click()
        expect(l('#view-metrics')).to_be_visible()
        if not l('[data-view=about]').is_visible(): l('.secondary-nav summary').click()
        l('[data-view=about]').click()
        expect(l('#view-about')).to_be_visible()
        choose('Памятка')
        l('#unified-start summary').click()
        expect(l('[data-queue-demo=K]')).to_be_visible()
    run('secondary-metrics-about-role-queue',secondary)
    c.close()

def memo_flow(browser):
    c=browser.new_context(viewport={'width':390,'height':844},permissions=['clipboard-read','clipboard-write'],reduced_motion='reduce')
    p=add_page(c); l=p.locator
    l('#analyze').click()
    for key,value,caption in [
        ('effective','2026-12-14T09:00','дат'),
        ('zone','UTC+08:00','пояс'),
        ('scope','Оплаченные вымышленные интернет-заказы','область'),
        ('transition','Для оплаты до перехода старый срок','переход'),
        ('source','Учебная инструкция, редакция 2','источник')]:
        def check():
            before=button(p).inner_text()
            assert caption.lower() in before.lower(),before
            if key=='effective':
                # Keyboard route from the result heading goes directly to the next action.
                p.keyboard.press('Tab')
                assert p.evaluate("document.activeElement.matches('[data-shift=\"0\"]')")
                p.keyboard.press('Enter')
            else: button(p).click()
            assert modal_closed(p) and focus_name(p)==key,(focus_name(p),before)
            assert field(p,key).is_visible()
            field(p,key).fill(value)
            saved=store(p)['runs'][0]['changes'][0].get('passport',{}).get(key)
            assert saved!=value,(key,'saved before confirmation')
            assert 'сохран' in button(p).inner_text().lower()
            button(p).click()
            assert modal_closed(p) and p.evaluate("document.activeElement.matches('form[data-passport=\"0\"] button[type=submit]')")
            assert store(p)['runs'][0]['changes'][0].get('passport',{}).get(key)!=value
            p.keyboard.press('Enter')
            assert store(p)['runs'][0]['changes'][0]['passport'][key]==value
        run('direct-missing-'+key+'-with-save-review',check)
        if not checks[-1]['pass']: break
    def paste_and_focus():
        expect(button(p)).to_have_text('Открыть памятку')
        button(p).click()
        expect(l('#shift-draft')).to_be_visible()
        text=l('#shift-text').input_value()
        assert '30 минут' in text and 'Учебная инструкция, редакция 2' in text and 'вымышленные' in text
        l('#shift-copy').click()
        expect(l('#shift-status')).to_contain_text(re.compile('скопир',re.I))
        assert p.evaluate('navigator.clipboard.readText()')==text
        p.keyboard.press('Escape')
        assert modal_closed(p) and p.evaluate("document.activeElement.matches('[data-shift=\"0\"]')")
    run('verified-memo-exact-clipboard-and-escape-focus',paste_and_focus)
    def edited_rules():
        l('#new-policy').fill('Самостоятельная отмена оплаченного заказа доступна в течение 10 минут после оплаты.')
        expect(button(p)).to_have_text('Сравнить заново')
        assert modal_closed(p)
        assert '30 минут' in store(p)['runs'][0]['newPolicy']
        button(p).click()
        assert modal_closed(p) and '10 минут' in store(p)['runs'][0]['newPolicy']
        expect(button(p)).to_have_text(re.compile('Уточнить'))
        assert '30 минут' in p.evaluate('navigator.clipboard.readText()') # no new silent copy
    run('recompare-explicit-no-stale-copy',edited_rules)
    c.close()

def multiple_and_stale(browser):
    c=browser.new_context(viewport={'width':390,'height':844})
    p=add_page(c); l=p.locator
    l('#old-policy').fill('Заказ можно отменить за 60 минут.\nПодтверждаем документ за 20 минут.')
    l('#new-policy').fill('Заказ можно отменить за 30 минут.\nПодтверждаем документ за 10 минут.')
    l('#analyze').click()
    def multi():
        assert l('[data-shift]:visible').count()==2
        assert 'Изменение 2 из 2' in l('.change-card').nth(1).inner_text()
        button(p,1).click()
        assert modal_closed(p) and p.evaluate("document.activeElement.closest('form').dataset.passport==='1'") and focus_name(p)=='effective'
        assert not l('#passport-0').evaluate('e => e.parentElement.open')
    run('multi-change-cta-targets-own-card',multi)
    def stale():
        other=add_page(c)
        other.locator('[data-view=documents]').click()
        other.locator('#doc-title').fill('Дополнительная вымышленная инструкция')
        other.locator('#doc-body').fill('Учебный текст')
        other.once('dialog',lambda d:d.accept())
        other.locator('#add-document').click()
        assert len(store(p)['documents'])==6
        expect(button(p,0)).to_have_text('Обновить страницу')
        assert modal_closed(p) and len(store(p)['documents'])==6
        p.once('dialog',lambda d:d.dismiss())
        button(p,0).click()
        assert modal_closed(p) and len(store(p)['documents'])==6
        expect(button(p,0)).to_have_text('Обновить страницу')
        p.once('dialog',lambda d:d.accept())
        button(p,0).click()
        expect(button(p,0)).to_have_text(re.compile('Уточнить'))
        assert len(store(p)['documents'])==6
    run('stale-tab-explicit-reload-no-copy-no-overwrite',stale)
    c.close()

try:
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.environ.get('BROWSER_BIN'))
        print('Chromium',b.version,'at',base,flush=True)
        for w,h in [(320,568),(390,844),(1280,800)]:
            run(str(w)+'-layout-complete',lambda:measured(b,w,h))
        run('320-touch-from-start-to-reviewed-memo',lambda:touch_flow(b))
        main_navigation(b);memo_flow(b);multiple_and_stale(b)
        b.close()
    report('no-page-errors',not problems,problems[:6])
    report('no-external-requests',all(x.startswith((url,'blob:'+url)) for x in seen),[x for x in seen if not x.startswith((url,'blob:'+url))])
finally:
    server.shutdown()
if os.environ.get('REPORT_JSON'):
    Path(os.environ['REPORT_JSON']).write_text(json.dumps(checks,ensure_ascii=False,indent=2))
fail=[r['id'] for r in checks if not r['pass']]
print('TOTAL',len(checks),'PASS',len(checks)-len(fail),'FAIL',fail)
raise SystemExit(bool(fail))
