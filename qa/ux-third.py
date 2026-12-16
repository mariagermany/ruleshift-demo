"""Synthetic RuleShift appeal acceptance. Run python qa/ux-third.py ."""
import functools, http.server, json, os, re, sys, threading
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent.parent
engine=os.environ.get('ENGINE','chromium')
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*_): pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url='http://127.0.0.1:%s/'%server.server_port
rows=[]
skipped=[]
traffic=set()
pageerrors=[]
ids=('closeAt','returnedAt','firstAgentAt')
facts=('customerGreeted','differentAgent','previousAgentSaidGoodbye','transferred')
BASE={
    320:{'submit':1683.3,'next':881.7,'quote':409.8,'copy':1399.8},
    390:{'submit':1478.2,'next':690.8,'quote':316.0,'copy':1186.0},
    1280:{'submit':932.2,'next':357.9,'quote':181.6,'copy':752.4}
}
def run(name,fn):
    ok=True
    try: info=fn()
    except Exception as ex: ok=False;info=' '.join(str(ex).split())[:600]
    rows.append({'id':name,'pass':ok,'detail':info})
    print('PASS' if ok else 'FAIL',name,info if info is not None else '',flush=True)

def new(browser,w=390,h=844):
    opts={'viewport':{'width':w,'height':h},'reduced_motion':'reduce','has_touch':w<600,'locale':'ru-RU','timezone_id':'Asia/Taipei'}
    if engine=='chromium':opts['permissions']=['clipboard-read','clipboard-write']
    ctx=browser.new_context(**opts)
    ctx.on('request',lambda req:traffic.add((req.method,req.url)))
    p=ctx.new_page()
    return goto(p)

def goto(p):
    p.on('pageerror',lambda err:pageerrors.append(str(err)))
    p.set_default_timeout(6000)
    p.goto(url+'appeals.html')
    return p

def get(p,id):return p.locator('#'+id)
def shown(p,id):return get(p,id).is_visible()
def sample(p,key):p.locator('[data-example='+key+']').click()
def click_submit(p):p.locator('#appeal-form button[type=submit]').click()
def values(p):return [get(p,k).input_value() for k in (*ids,'appeal-timezone')]
def status(p):return get(p,'decision').get_attribute('data-status')
def field(p,id,value):
    n=get(p,id)
    if n.evaluate('e=>e.tagName')=='SELECT':n.select_option(value)
    else:n.fill(value)
def local(p,*times):
    for k,val in zip(ids,times):
        if val and 'T' not in val:val='2026-12-15T'+val
        field(p,k,val)
def focus(p):return p.evaluate('document.activeElement.id')
def summary(p,id,expected=True):
    x=get(p,id)
    if x.evaluate('e=>e.open')!=expected:
        x.locator('summary').first.click()
def y(p,selector):
    box=p.locator(selector).bounding_box()
    return box['y']+p.evaluate('scrollY')
def expect_gated(p,expected):
    assert shown(p,'outcome') and status(p)==expected and not shown(p,'export')
    assert not shown(p,'copy') and get(p,'copy').is_disabled() and not get(p,'preview').input_value()
def blank(p):
    assert not shown(p,'outcome') and not shown(p,'export') and not shown(p,'copy')
    assert not get(p,'reviewed').is_checked() and not get(p,'preview').input_value()
def checked_choice(p):
    assert re.search('свер|проверь',get(p,'next').inner_text(),re.I)
    assert shown(p,'export') and get(p,'copy').is_disabled() and not get(p,'reviewed').is_checked()
def headings(p):
    assert shown(p,'evidence') and 'Вымышленная' in get(p,'source').inner_text()
    assert re.search(r'30\s+минут',get(p,'quote').inner_text())
    assert '01.01.2026' in get(p,'effective').inner_text()
def timing(p):
    return (get(p,'return-min').text_content(),get(p,'agent-min').text_content())
def require_direction(p):
    n=get(p,'next').inner_text().strip()
    assert n and len(n)>12,n
    assert re.search(r'уточн|свер|провер|не форм|не нужно|не стоит|снижение|снижени|сняли|не готов|правило требует|выберите|не подтверж|не хватает|сведения',n,re.I),n

def layout(browser,w,h):
    p=new(browser,w,h)
    try:
        def initial():
            g=y(p,'#appeal-form button[type=submit]')
            assert p.evaluate('document.documentElement.scrollWidth')==w
            assert get(p,'appeal-timezone').is_visible() and not get(p,'appeal-timezone').input_value()
            assert p.locator('[id$="-offset"]:visible').count()==0
            assert all(get(p,id).get_attribute('type')=='datetime-local' for id in ids)
            assert all(v=='' for v in values(p)),values(p)
            assert g<=BASE[w]['submit']+4,('submit moved further down',g,BASE[w]['submit'])
            return {'top_to_submit_before':BASE[w]['submit'],'top_to_submit_after':round(g,1)}
        run(str(w)+'-form-native-dates-shared-zone-no-overflow',initial)
        def verdict():
            sample(p,'short')
            expect(get(p,'outcome')).to_be_visible()
            assert status(p)=='not_required' and focus(p) in ('outcome','decision','outcome-title'),focus(p)
            headings(p);checked_choice(p)
            assert not get(p,'result-details').evaluate('e=>e.open')
            assert not get(p,'export-details').evaluate('e=>e.open')
            assert not shown(p,'timing') and not shown(p,'preview') and not shown(p,'reasons')
            outcome=y(p,'#decision')
            gaps={label:round(y(p,selector)-outcome,1) for label,selector in [('next','#next'),('quote','#evidence'),('copy','#copy')]}
            assert all(0<gaps[key]<BASE[w][key]*0.7 for key in gaps),gaps
            assert gaps['next']<=145 and gaps['quote']<=220,gaps
            assert y(p,'#copy')<y(p,'#export-details') and y(p,'#next')<y(p,'#result-details')
            assert p.evaluate('document.documentElement.scrollWidth')==w
            return {'verdict_gap_before':BASE[w],'verdict_gap_after':gaps}
        run(str(w)+'-decision-then-action-quote-copy-details-closed',verdict)
    finally:p.context.close()

def examples_and_keyboard(browser):
    p=new(browser)
    try:
        def examples():
            sample(p,'short')
            assert values(p)==['2026-12-15T10:00','2026-12-15T10:05','2026-12-15T10:06','+03:00'],values(p)
            headings(p);checked_choice(p)
            sample(p,'long');expect_gated(p,'required');headings(p);require_direction(p)
            assert 'основания нет' in get(p,'decision').inner_text() and 'приветствия' in get(p,'next').inner_text()
            sample(p,'review');expect_gated(p,'review');headings(p);require_direction(p)
        run('examples-fill-shared-zone-all-three-distinct-verdicts',examples)
        def keyboard():
            short=p.locator('[data-example=short]')
            short.focus();p.keyboard.press('Enter')
            assert focus(p) in ('outcome-title','decision','outcome')
            assert not get(p,'result-details').evaluate('e=>e.open') and not get(p,'export-details').evaluate('e=>e.open')
            get(p,'result-details').locator('summary').focus()
            p.keyboard.press('Space')
            assert get(p,'result-details').evaluate('e=>e.open') and shown(p,'timing') and shown(p,'reasons')
            assert timing(p)==('5 мин','6 мин'),timing(p)
            get(p,'export-details').locator('summary').focus()
            p.keyboard.press('Enter')
            assert shown(p,'preview')
            assert get(p,'preview').evaluate('el=>el.readOnly')
            assert get(p,'copy').is_disabled()
            get(p,'reviewed').focus();p.keyboard.press('Space')
            assert get(p,'reviewed').is_checked() and get(p,'copy').is_enabled()
            sample(p,'review')
            assert not get(p,'result-details').evaluate('e=>e.open') and not get(p,'export-details').evaluate('e=>e.open')
        run('keyboard-result-focus-details-and-confirmation',keyboard)
        def reverse_grade():
            sample(p,'long')
            get(p,'qa-fault').select_option('unnecessary');blank(p)
            click_submit(p);assert status(p)=='required'
            headings(p);checked_choice(p)
            assert 'за повторное приветствие' in get(p,'preview').input_value()
        run('reversal-available-when-positive-greeting-was-penalized',reverse_grade)
        def no_grade_or_unknown():
            sample(p,'short')
            get(p,'qa-fault').select_option('');blank(p)
            click_submit(p);expect_gated(p,'not_required');require_direction(p)
            assert shown(p,'change-fault')
            get(p,'change-fault').focus();p.keyboard.press('Enter')
            assert focus(p)=='qa-fault'
            get(p,'qa-fault').select_option('missing')
            get(p,'transferred').select_option('')
            click_submit(p);expect_gated(p,'review');require_direction(p)
            assert 'передали ли чат другому оператору' in get(p,'next').inner_text().lower()
            assert shown(p,'clarify-appeal-fact')
            get(p,'clarify-appeal-fact').focus();p.keyboard.press('Enter')
            assert focus(p)=='transferred'
            summary(p,'result-details')
            assert 'Не хватает' in get(p,'reasons').inner_text()
            sample(p,'review')
            assert not shown(p,'clarify-appeal-fact')
        run('unknown-fact-or-grade-never-produces-copy',no_grade_or_unknown)
    finally:p.context.close()

def times_and_offsets(browser):
    p=new(browser)
    try:
        def manual_date():
            for k in facts:get(p,k).select_option('no')
            get(p,'qa-fault').select_option('missing')
            local(p,'10:00','10:05','10:06')
            click_submit(p);expect_gated(p,'review')
            assert not get(p,'appeal-timezone').input_value()
            hint=get(p,'next').inner_text()
            assert 'общий часовой пояс' in hint and 'В каждом времени' not in hint,hint
            assert shown(p,'fix-appeal-time')
            get(p,'fix-appeal-time').focus();p.keyboard.press('Enter')
            assert focus(p)=='appeal-timezone'
            field(p,'appeal-timezone','+03:00');click_submit(p)
            assert status(p)=='not_required';checked_choice(p)
            assert timing(p)==('5 мин','6 мин')
        run('manual-mode-never-guesses-local-timezone-and-uses-one-explicit-offset',manual_date)
        def date_errors():
            sample(p,'short')
            for invalid in ('2026-12-15T25:00','2026-02-30T10:00'):
                # datetime-local normalizes impossible values to empty before the engine. This
                # mirrors the browser's handling of a mistyped or pasted impossible local time.
                get(p,'closeAt').evaluate("(e,s)=>{e.value=s;e.dispatchEvent(new Event('input',{bubbles:true}));}",invalid)
                assert not get(p,'closeAt').input_value()
                blank(p);click_submit(p);expect_gated(p,'review')
                assert not shown(p,'evidence') and shown(p,'fix-appeal-time')
                get(p,'fix-appeal-time').click()
                assert focus(p)=='closeAt'
            local(p,'10:00','','10:06')
            click_submit(p);expect_gated(p,'review')
            local(p,'10:00','09:59','10:06')
            click_submit(p);expect_gated(p,'review')
            assert not shown(p,'evidence')
        run('empty-impossible-or-out-of-order-dates-safe-unknown',date_errors)
        def offset_errors():
            sample(p,'short')
            for wrong in ('+23:30','+14:01','-12:01','-00:00','Asia/Taipei','нет'):
                field(p,'appeal-timezone',wrong);blank(p);click_submit(p);expect_gated(p,'review')
                assert not shown(p,'evidence')
            for allowed in ('+14:00','-12:00','Z'):
                field(p,'appeal-timezone',allowed);click_submit(p)
                assert status(p)=='not_required';checked_choice(p)
        run('illegal-offsets-rejected-legal-edges-accepted',offset_errors)
        def boundaries():
            sample(p,'short')
            for ret,first,exp in [('10:29','10:29:59','not_required'),('10:29','10:30','review'),('10:30','10:31','review'),('10:31','10:36','review')]:
                local(p,'10:00',ret,first);click_submit(p)
                assert status(p)==exp,(ret,first,status(p))
                if exp=='review':expect_gated(p,exp)
                else:checked_choice(p)
        run('exact-30-minutes-stays-unknown-and-29m59s-still-below-threshold',boundaries)
        def mixed():
            sample(p,'short');field(p,'appeal-timezone','+03:00')
            summary(p,'appeal-time-overrides')
            field(p,'returnedAt-offset','+08:00');field(p,'firstAgentAt-offset','-05:00')
            local(p,'10:00','15:05','02:06')
            summary(p,'appeal-time-overrides',False)
            assert not shown(p,'returnedAt-offset')
            click_submit(p);assert status(p)=='not_required'
            checked_choice(p);assert timing(p)==('5 мин','6 мин'),timing(p)
            local(p,'10:00','15:30','02:31')
            click_submit(p);expect_gated(p,'review');assert timing(p)==('30 мин','31 мин'),timing(p)
            summary(p,'appeal-time-overrides')
            field(p,'returnedAt-offset','+23:30')
            click_submit(p);expect_gated(p,'review');assert not shown(p,'evidence')
            get(p,'fix-appeal-time').click()
            assert focus(p)=='returnedAt-offset'
        run('mixed-offsets-survive-collapse-convert-and-reject-invalid-override',mixed)
        def clear_and_examples():
            sample(p,'short')
            summary(p,'appeal-time-overrides')
            field(p,'returnedAt-offset','+08:00')
            sample(p,'short')
            assert values(p)[-1]=='+03:00'
            assert all(not get(p,f'{k}-offset').input_value() for k in ids)
            assert status(p)=='not_required'
            get(p,'reviewed').check()
            summary(p,'result-details')
            summary(p,'export-details')
            p.locator('#appeal-form button[type=reset]').click()
            assert values(p)==['','','',''],values(p)
            assert all(not get(p,k).input_value() for k in (*facts,'qa-fault'))
            assert all(not get(p,f'{k}-offset').input_value() for k in ids)
            assert not get(p,'appeal-time-overrides').evaluate('e=>e.open')
            assert not get(p,'result-details').evaluate('e=>e.open')
            assert not get(p,'export-details').evaluate('e=>e.open')
            blank(p)
        run('reset-clears-inputs-offset-overrides-and-copy',clear_and_examples)
    finally:p.context.close()

def local_copy_and_tabs(browser):
    p=new(browser)
    try:
        sample(p,'short')
        def output():
            assert get(p,'copy').is_disabled()
            preview=get(p,'preview').input_value()
            assert preview.startswith('Учебный пример.') and '5 мин' in preview and '6 мин' in preview
            assert get(p,'quote').inner_text() in preview
            get(p,'reviewed').check()
            assert get(p,'copy').is_enabled()
            if engine=='chromium':
                await_clip=lambda: p.evaluate("navigator.clipboard.readText()")
                p.evaluate("navigator.clipboard.writeText('sentinel-before-copy')")
                assert await_clip()=='sentinel-before-copy'
                get(p,'copy').click()
                expect(get(p,'copy-status')).to_contain_text(re.compile('скопир',re.I))
                cells=await_clip().split('\t')
                assert cells==['','','','','Повторное приветствие',preview],cells
                return {'columns':len(cells),'row_len':len(await_clip())}
            skipped.append('Chromium-only Clipboard permission; WebKit verifies review gate and text preview')
        run('exact-six-column-tsv-only-after-review',output)
        def invalidations():
            for id,val in [('firstAgentAt','2026-12-15T10:30'),('appeal-timezone','+23:30'),('transferred','yes')]:
                sample(p,'short');get(p,'reviewed').check();assert get(p,'copy').is_enabled()
                field(p,id,val);blank(p);assert get(p,'copy').is_disabled()
        run('any-date-shared-zone-or-fact-edit-disarms-reviewed-copy',invalidations)
        def tabs():
            sample(p,'short');get(p,'reviewed').check()
            preview=get(p,'preview').input_value()
            q=goto(p.context.new_page())
            assert values(q)==['','','',''] and not shown(q,'outcome')
            sample(q,'review');expect_gated(q,'review')
            assert get(p,'preview').input_value()==preview and get(p,'reviewed').is_checked()
            field(p,'appeal-timezone','+23:30');blank(p)
            expect_gated(q,'review')
            p.reload();assert values(p)==['','','',''] and not shown(p,'outcome')
            assert p.evaluate('localStorage.length===0 && sessionStorage.length===0')
            q.close()
        run('no-appeal-state-sharing-across-tabs-or-reloads',tabs)
    finally:p.context.close()

def empty(value):
    assert not value,value

try:
    with sync_playwright() as s:
        b=getattr(s,engine).launch(executable_path=os.environ.get('BROWSER_BIN'))
        print(engine,b.version,root,flush=True)
        for w,h in ((320,568),(390,844),(1280,800)):layout(b,w,h)
        examples_and_keyboard(b);times_and_offsets(b);local_copy_and_tabs(b)
        b.close()
    run('no-unhandled-browser-errors',lambda:empty(pageerrors))
    run('static-files-only-no-network-submission',lambda:empty([(m,x) for m,x in traffic if m!='GET' or not x.startswith((url,'blob:'+url))]))
finally:
    server.shutdown()
if os.environ.get('REPORT_JSON'):
    Path(os.environ['REPORT_JSON']).write_text(json.dumps({'checks':rows,'skipped':skipped},ensure_ascii=False,indent=2))
failed=[r['id'] for r in rows if not r['pass']]
print('TOTAL',len(rows),'PASS',len(rows)-len(failed),'FAIL',failed,'SKIP',skipped)
raise SystemExit(bool(failed))
