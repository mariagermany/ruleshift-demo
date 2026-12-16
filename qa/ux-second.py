"""RuleShift UX-2 acceptance on synthetic data. Run python qa/ux-second.py ."""
import functools, http.server, json, os, re, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

base=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent.parent
engine=os.environ.get('ENGINE','chromium')
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_): pass
server=http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet,directory=str(base)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:%s/'%server.server_port
stats=[]
page_errors=[]
requests=set()
skipped=[]
def check(tag, fn):
    try: detail=fn(); ok=True
    except Exception as e: detail=' '.join(str(e).split())[:500];ok=False
    stats.append({'id':tag,'pass':ok,'details':detail})
    print('PASS' if ok else 'FAIL',tag,detail if detail is not None else '',flush=True)
    return ok

def page(browser,w=390,h=844):
    config={'viewport':{'width':w,'height':h},'has_touch':w<500,'reduced_motion':'reduce'}
    if engine=='chromium': config['permissions']=['clipboard-read','clipboard-write']
    c=browser.new_context(**config)
    p=c.new_page()
    p.set_default_timeout(6000)
    p.on('pageerror',lambda err:page_errors.append(str(err)))
    c.on('request',lambda req:requests.add(req.url))
    p.goto(url)
    return p

def state(p): return p.evaluate("JSON.parse(localStorage.getItem('ruleshift_public_demo_kb_v1'))")
def focused(p): return p.evaluate('document.activeElement.id')
def field(p,id): return p.locator('#'+id)
def click(p,id): field(p,id).click()
def body(p): return field(p,'kb-text')
def rules(p): return (field(p,'old-policy').input_value(),field(p,'new-policy').input_value())
def goto_kb(p): p.locator('[data-view=documents]').click()
def show_pass(p): p.locator('[data-shift="0"]').click()
def action(p): return p.locator('[data-shift="0"]')
def confirm_with(p, callback, accept=True):
    p.once('dialog',lambda dialog:dialog.accept() if accept else dialog.dismiss())
    callback()
def actionable(p):return field(p,'kb-confirm').is_visible() and field(p,'kb-confirm').is_enabled()
plain='Учебная инструкция о возврате.\nПроверяйте оплату перед уточнением.'
metadata={'Название:':'Вымышленный возврат','Версия:':'r1','Источник:':'https://example.invalid/ux2/returns','Действует с:':'2026-12-01T09:00','Часовой пояс:':'+03:00','Область:':'Проверочные заказы'}
def block(changes=None, *, with_body=plain, omit=()):
    d={**metadata,**(changes or {})}
    return '\n'.join(f'{k} {v}' for k,v in d.items() if k not in omit)+'\nТекст:\n'+with_body

def check_missing(p,id,raw,term):
    assert body(p).input_value()==raw,'pasted source changed'
    assert not actionable(p),'invalid input offered save'
    assert not state(p).get('kbVersions'),'incomplete input changes stored KB'
    assert focused(p)==id,('focused',focused(p),'expected',id)
    if id!='kb-text': assert field(p,'kb-details').evaluate('e=>e.open')
    err=field(p,'kb-form-error')
    expect(err).to_be_visible()
    s=err.inner_text()
    assert term in s.lower(),s
    return s

def focus_plain_flow(browser,w,h,expected_top):
    p=page(browser,w,h); box=field(p,'analyze').bounding_box()
    def geom():
        assert box['height']>=44 and box['y']+box['height']<=h and box['y']>=0,box
        assert abs(box['y']-expected_top)<24,('fold layout changed',box['y'],expected_top)
        assert not field(p,'compare-paste').is_visible()
        return {'cta':round(box['y'],1),'height':round(box['height'],1)}
    check(f'{w}-first-screen-unchanged',geom)
    goto_kb(p)
    def plain_missing():
        body(p).fill(plain);click(p,'kb-check')
        return check_missing(p,'kb-title',plain,'назван')
    check(f'{w}-paste-only-focuses-title',plain_missing)
    def metadata_error():
        assert p.evaluate('document.documentElement.scrollWidth')<=w
        assert field(p,'kb-title').is_visible()
    check(f'{w}-no-overflow-showing-the-error',metadata_error)
    def plain_save():
        for id,value,word,next_id in [('kb-title','Новая проверка','верси','kb-version'),
                                      ('kb-version','u2','источник','kb-source-url')]:
            field(p,id).fill(value);click(p,'kb-check');check_missing(p,next_id,plain,word)
        field(p,'kb-source-url').fill('https://example.invalid/manual');click(p,'kb-check')
        assert actionable(p) and not state(p).get('kbVersions') and len(state(p)['documents'])==5
        click(p,'kb-confirm')
        k=state(p)['kbVersions'][0]
        assert k['text']==plain and not k.get('effectiveFrom') and not k.get('scope') and k['status']=='pending'
        assert len(state(p)['documents'])==5
        assert not p.locator('[data-kb-active]').count(),'undated data must not be offered activation'
        assert state(p)['kbVersions'][0]['status']=='pending','missing date was invented or auto-activated'
    check(f'{w}-required-fields-filled-manually-without-inventing-optionals',plain_save)
    p.context.close()

def labelled_flow(browser):
    p=page(browser);goto_kb(p)
    def declared():
        raw=block()
        # The whole one-block source can be pasted without opening the metadata drawer.
        assert not field(p,'kb-details').evaluate('e=>e.open')
        body(p).fill(raw);click(p,'kb-check')
        assert actionable(p) and body(p).input_value()==raw
        assert not state(p).get('kbVersions') and len(state(p)['documents'])==5
        assert not field(p,'kb-details').evaluate('e=>e.open')
        expect(field(p,'kb-preview')).to_contain_text(metadata['Название:'])
        click(p,'kb-confirm')
        k=state(p)['kbVersions'][0]
        assert [k[x] for x in ('title','version','sourceUrl','text','effectiveFrom','scope','status')]==[
          metadata['Название:'],metadata['Версия:'],metadata['Источник:'],plain,
          metadata['Действует с:']+metadata['Часовой пояс:'],metadata['Область:'],'pending'],k
        assert len(state(p)['documents'])==5
        p.locator('[data-kb-active]').first.click()
        assert state(p)['kbVersions'][0]['status']=='active' and len(state(p)['documents'])==6
    check('labelled-block-preview-confirm-separate-activation',declared)
    def editing_preview():
        body(p).fill(block({'Версия:':'r2'}));click(p,'kb-check')
        assert actionable(p)
        body(p).fill(block({'Версия:':'r3'}))
        assert not actionable(p) and [k['version'] for k in state(p)['kbVersions']]==['r1']
    check('changing-paste-invalidates-confirmation',editing_preview)
    def duplicate_conflict():
        original=state(p)
        for raw in (block(),block(with_body=plain+'\nИзменено без новой версии.')):
            body(p).fill(raw);click(p,'kb-check')
            assert not actionable(p) and body(p).input_value()==raw and state(p)==original
    check('duplicate-and-conflicting-same-version-protected',duplicate_conflict)
    p.context.close()
    for caption,raw,id,term in [
      ('missing-labelled-title',block(omit=['Название:']),'kb-title','назван'),
      ('missing-labelled-version',block(omit=['Версия:']),'kb-version','верси'),
      ('missing-labelled-source',block(omit=['Источник:']),'kb-source-url','источник'),
      ('invalid-labelled-source',block({'Источник:':'не ссылка'}),'kb-text','ссылк'),
      ('missing-zone',block(omit=['Часовой пояс:']),'kb-zone','пояс'),
      ('missing-date',block(omit=['Действует с:']),'kb-effective','дат'),
      ('invalid-date',block({'Действует с:':'2026-02-30T09:00'}),'kb-text','дат'),
      ('invalid-zone',block({'Часовой пояс:':'+23:30'}),'kb-text','пояс')]:
        p=page(browser);goto_kb(p)
        def verify():
            body(p).fill(raw);click(p,'kb-check')
            return check_missing(p,id,raw,term)
        check(caption,verify);p.context.close()
    def correct_just_missing():
        p=page(browser);goto_kb(p)
        raw=block(omit=['Источник:'])
        body(p).fill(raw);click(p,'kb-check')
        assert focused(p)=='kb-source-url'
        field(p,'kb-source-url').fill('https://example.invalid/corrected')
        click(p,'kb-check')
        assert actionable(p) and state(p).get('kbVersions',[])==[] and body(p).input_value()==raw
        click(p,'kb-confirm')
        k=state(p)['kbVersions'][0]
        assert k['title']==metadata['Название:'] and k['version']==metadata['Версия:'] and k['sourceUrl']=='https://example.invalid/corrected'
        assert k['text']==plain and k['status']=='pending'
        p.context.close()
    check('only-missing-metadata-needs-typing',correct_just_missing)
    def header_errors():
        p=page(browser);goto_kb(p)
        for raw,word in [(block().replace('\nТекст:\n','\n',1),'текст'),
                         (block().replace('\nТекст:\n','\nВерсия: дубль\nТекст:\n',1),'один раз')]:
            body(p).fill(raw);click(p,'kb-check')
            check_missing(p,'kb-text',raw,word)
        p.context.close()
    check('unclosed-header-and-duplicate-label-guard',header_errors)
    def conflicting_manual():
        p=page(browser);goto_kb(p)
        p.locator('#kb-details summary').click()
        field(p,'kb-title').fill('Уже введённое другое название')
        raw=block()
        body(p).fill(raw);click(p,'kb-check')
        check_missing(p,'kb-title',raw,'не совпадает')
        assert field(p,'kb-title').input_value()=='Уже введённое другое название'
        field(p,'kb-title').fill('');click(p,'kb-check')
        assert actionable(p) and body(p).input_value()==raw
        p.context.close()
    check('manual-metadata-conflict-explained-without-overwriting',conflicting_manual)

def json_flow(browser):
    p=page(browser);goto_kb(p)
    def guard_file():
        f=field(p,'kb-file')
        details=p.locator('details:has(#kb-file)').first
        if not details.evaluate('e=>e.open'):details.locator('summary').first.click()
        original=state(p)
        for content in (b'{ broken', b'{"format":"incorrect","pages":[{}]}'):
            f.set_input_files({'name':'malformed.json','mimeType':'application/json','buffer':content})
            expect(field(p,'kb-status')).to_contain_text(re.compile(r'JSON|ошиб',re.I))
            assert not actionable(p) and state(p)==original
        sample=field(p,'kb-sample-json')
        expect(sample).to_be_visible()
        with p.expect_download() as d: sample.click()
        data=json.loads(Path(d.value.path()).read_text())
        assert data.get('format')=='ruleshift-kb-v1' and data['pages'][0]['sourceUrl'].startswith('https://example.invalid'),data
        f.set_input_files({'name':'sample.json','mimeType':'application/json','buffer':json.dumps(data,ensure_ascii=False).encode()})
        expect(field(p,'kb-confirm')).to_be_enabled()
        assert field(p,'kb-preview').is_visible() and state(p)==original
        click(p,'kb-confirm')
        assert len(state(p)['kbVersions'])==len(data['pages']) and len(state(p)['documents'])==5
        assert all(k['status']=='pending' for k in state(p)['kbVersions'])
    check('broken-json-guard-and-downloadable-example-round-trip',guard_file)
    p.context.close()

def compare_flow(browser):
    p=page(browser);old_default,new_default=rules(p)
    initial=state(p)
    def setup():
        inner=field(p,'compare-paste-details')
        parents=inner.locator('xpath=ancestor::details').all()
        for el in reversed(parents):
            if not el.evaluate('e=>e.open'):el.locator('summary').first.click()
        if not inner.evaluate('e=>e.open'):inner.locator('summary').first.click()
    def select(raw):
        field(p,'compare-paste').fill(raw)
    def apply(accept=True):
        confirm_with(p,lambda:click(p,'compare-paste-apply'),accept)
    raw='Было:\nЗаказ можно отменить за 60 минут.\nНапишите оператору.\n\nСтало: Заказ можно отменить за 10 минут.\nНапишите оператору.'
    old_new=('Заказ можно отменить за 60 минут.\nНапишите оператору.','Заказ можно отменить за 10 минут.\nНапишите оператору.')
    def invalid():
        setup()
        for invalid in ['Было:\nПрежний текст','Было:\nПрежний\nСтало:\n','Старая редакция:\nПервая\nБыло:\nДубль\nСтало:\nНовая','Посторонний текст\nБыло: А\nСтало: Б']:
            select(invalid);click(p,'compare-paste-apply')
            assert rules(p)==(old_default,new_default) and state(p)==initial and field(p,'compare-paste').input_value()==invalid
            assert field(p,'compare-paste-status').inner_text().strip()
    check('batch-compare-rejects-missing-empty-duplicate-and-preamble',invalid)
    def canceled():
        manual=old_default+'\nМоя ручная правка.'
        field(p,'old-policy').fill(manual)
        select(raw);apply(False)
        assert rules(p)==(manual,new_default) and state(p)==initial and field(p,'compare-paste').input_value()==raw
    check('batch-compare-cancel-keeps-both-fields-and-paste',canceled)
    def updates():
        apply()
        assert rules(p)==old_new and state(p)==initial and focused(p)=='analyze'
        assert not p.locator('#results').is_visible()
        click(p,'analyze')
        assert state(p)['runs'][0]['oldPolicy']==old_new[0] and state(p)['runs'][0]['newPolicy']==old_new[1]
        setup();select('Старая редакция:\n'+old_new[0]+'\nНовая редакция:\n'+old_new[1].replace('10','7'))
        apply()
        assert field(p,'new-policy').input_value().startswith('Заказ можно отменить за 7 минут.')
        expect(action(p)).to_have_text('Сравнить заново')
        assert not field(p,'shift-draft').is_visible() and state(p)['runs'][0]['newPolicy']==old_new[1]
        show_pass(p)
        assert state(p)['runs'][0]['newPolicy'].startswith('Заказ можно отменить за 7 минут.')
        assert not field(p,'shift-draft').is_visible()
    check('batch-compare-fill-then-explicit-new-run-no-stale-memo',updates)
    p.context.close()

def memo_flow(browser):
    p=page(browser)
    l=p.locator
    def open_memo():
        click(p,'analyze');show_pass(p)
        assert focused(p)=='effective-0' and not field(p,'shift-draft').is_visible()
        l('[data-pass-demo]').click()
        # One confirmed finding should appear; do not leak other findings into the message.
        first=l('.finding').first
        first_title=first.locator('h4').first.inner_text()
        second_title=l('.finding').nth(1).locator('h4').first.inner_text()
        first.locator('[data-status=outdated]').click()
        show_pass(p)
        expect(field(p,'shift-draft')).to_be_visible()
        t=field(p,'shift-text').input_value()
        lines=t.splitlines()
        headings=['Что изменилось','Как отвечать','Когда уточнить']
        indexes=[lines.index(h) for h in headings]
        assert indexes[0]==0 and indexes==sorted(set(indexes)) and all(lines[i-1]=='' for i in indexes[1:]),t
        assert all(s in t for s in ['30 минут','60 минут','14.12.2026 09:00','UTC+08:00','Оплаченные интернет-заказы','Учебный регламент','Оплата ровно в 09:00 и позднее',first_title]),t
        assert second_title not in t,t
        return {'characters':len(t),'lines':len(lines),'headings':headings}
    if check('three-sections-and-only-confirmed-documents',open_memo):
        def clipboard():
            raw=field(p,'shift-text').input_value()
            # Keep trailing whitespace and a blank line intentionally. Copy must not rewrite manual edits.
            edit=raw+'\n\nПроверка вручную\n• Ёлка, 日本語, e\u0301, 🧪  '
            field(p,'shift-text').fill(edit)
            click(p,'shift-copy')
            expect(field(p,'shift-status')).to_contain_text(re.compile('Скопировано',re.I))
            assert p.evaluate('navigator.clipboard.readText()')==edit
            target=p.context.new_page()
            target.route(url+'qa-chat',lambda r:r.fulfill(status=200,content_type='text/html; charset=utf-8',body='<meta charset="utf-8"><title>Local dummy chat</title><textarea aria-label="Сообщение" rows="20"></textarea>'))
            target.goto(url+'qa-chat');composer=target.get_by_role('textbox')
            composer.focus();target.keyboard.press('Control+V')
            expect(composer).to_have_value(edit)
            target.close()
        if engine=='chromium': check('exact-edited-utf8-clipboard-round-trip-to-offline-chat',clipboard)
        else: skipped.append('Chromium-only clipboard permission and offline real paste path')
    p.context.close()
    def viewer_ready():
        p=page(browser);click(p,'analyze');show_pass(p)
        p.locator('[data-pass-demo]').click()
        p.locator('.secondary-nav summary').click();field(p,'role').select_option('viewer')
        assert field(p,'analyze').is_disabled() and not p.locator('form[data-passport]').count()
        show_pass(p);expect(field(p,'shift-draft')).to_be_visible()
        text=field(p,'shift-text').input_value(); assert '30 минут' in text
        assert field(p,'shift-text').evaluate('e=>e.readOnly')
        assert field(p,'shift-copy').is_enabled()
        if engine=='chromium':
            click(p,'shift-copy');expect(field(p,'shift-status')).to_contain_text(re.compile('Скопировано',re.I))
            assert p.evaluate('navigator.clipboard.readText()')==text
        p.context.close()
    check('viewer-reads-ready-memo-without-editing',viewer_ready)
    def viewer_missing():
        p=page(browser);click(p,'analyze')
        p.locator('.secondary-nav summary').click();field(p,'role').select_option('viewer')
        assert field(p,'analyze').is_disabled() and not p.locator('form[data-passport]').count()
        assert not action(p).is_visible() and not field(p,'shift-draft').is_visible()
        p.context.close()
    check('viewer-missing-passport-no-fake-ready',viewer_missing)

def assert_empty(value):
    assert not value,value
try:
    with sync_playwright() as p:
        b=getattr(p,engine).launch(executable_path=os.environ.get('BROWSER_BIN'))
        print(engine,b.version,base,flush=True)
        for w,h,y in [(320,568,373.3),(390,844,348.6),(1280,800,208.6)]:
            focus_plain_flow(b,w,h,y)
        labelled_flow(b);json_flow(b);compare_flow(b);memo_flow(b);b.close()
    check('no-unhandled-page-errors',lambda:assert_empty(page_errors))
    check('no-external-network-requests',lambda:assert_empty([r for r in requests if not r.startswith((url,'blob:'+url))]))
finally:
    server.shutdown()
if os.environ.get('REPORT_JSON'):
    Path(os.environ['REPORT_JSON']).write_text(json.dumps({'checks':stats,'skipped':skipped},ensure_ascii=False,indent=2))
failed=[r['id'] for r in stats if not r['pass']]
print('TOTAL',len(stats),'PASS',len(stats)-len(failed),'FAIL',failed,'SKIP',skipped)
raise SystemExit(bool(failed))
