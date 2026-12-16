from probe import *
import collections,traceback,csv,io
testResults=[]; urls=set(); pageerrors=[]
def report(tag,ok,*details):
    testResults.append({'id':tag,'pass':bool(ok),'log':str(details)[:250]})
    print("PASS" if ok else "FAIL",tag, *(details if not ok else []),flush=True)
def section(name,fun):
    c=b.new_context(viewport={'width':390,'height':844},permissions=['clipboard-write','clipboard-read'], locale='ru-RU',timezone_id='Asia/Taipei')
    c.on('request',lambda r:urls.add(r.url))
    p=tab(b,c);p.on('pageerror',lambda e:pageerrors.append(str(e)))
    try:fun(p,*api(p))
    except Exception as ex:
      report(name+' ran to end',False,traceback.format_exc()[-550:])
    c.close()
def open_more(page, selector):
    target=page.locator(selector).first
    if not target.is_visible():
        page.locator('.secondary-nav summary').click()
    return target

def show_view(page, name):
    open_more(page,'[data-view='+name+']').click()

def open_passport(page, index=0):
    summary=page.locator('#passport-'+str(index))
    if summary.evaluate("e => !e.parentElement.open"):
        summary.click()

def case1(p,l,click,fill,t,st):
    report('demo-inputs',len(st()['documents'])==5 and not st()['runs'] and '30 минут' in l('#new-policy').input_value())
    click('#analyze'); findings=st()['runs'][0]['findings']
    report('first-results',collections.Counter(x['kind'] for x in findings)=={'old_value':2,'related':1} and len(st()['runs'])==1)
    click('[data-shift]')
    report('draft-gate-before-passport',not l('#shift-draft').is_visible() and not l('#shift-copy').is_visible() and p.evaluate("document.activeElement.name === 'effective'"))
    click('[data-status=outdated]'); click('#analyze');p.reload();report('rerun-same-no-duplicate-or-lost-review',len(st()['runs'])==1 and st()['runs'][0]['findings'][0]['status']=='outdated')
    open_passport(p);click('[data-pass-demo]');click('[data-shift]');draft=l('#shift-text').input_value();report('draft-confirmed-only',findings[0]['docTitle'] in draft and findings[1]['docTitle'] not in draft and findings[2]['docTitle'] not in draft)
    click('#shift-copy');p.wait_for_timeout(90);clip=p.evaluate("navigator.clipboard.readText()");report('copy-exact-confirmed-draft',clip==draft)
    p.keyboard.press('Escape');report('escape-return-focus',not l('#shift-draft').is_visible() and p.evaluate("document.activeElement.matches('[data-shift]')"))
    click('.case-panel summary')
    for x,key in [('before','Можно предложить'),('after','Нельзя обещать')]:
      click('[data-case-example='+x+']');report('case-45-'+x, key in t('[data-case-result]'))
    fill('#case-paid-0','2026-12-14T09:00')
    report('case-result-discard-on-edit',not t('[data-case-result]').strip())
    for count,key in [('29','Можно предложить'),('30','Уточните'),('31','Нельзя обещать'),('-1','Введите'),('2.5','Введите')]:
      fill('#case-elapsed-0',count);click('[data-case-form] button[type=submit]');report('case-change-exactly-0900-'+count,key in t('[data-case-result]'),t('[data-case-result]')[:130])
    p.reload(); report('case-no-retention',l('#case-elapsed-0').input_value()=='' and l('#case-paid-0').input_value()=='')
    open_more(p,'#role').select_option('viewer');report('viewer-write-controls',l('#analyze').is_disabled() and l('[data-status=outdated]').first.is_disabled() and l('#old-policy').get_attribute('readonly')!=None and not l('[data-passport]').count())
    open_more(p,'#role').select_option('editor')
    click('.run-summary summary')
    with p.expect_download() as x: click('#download-report')
    rows=list(csv.reader(io.StringIO(Path(x.value.path()).read_text(encoding='utf-8-sig')), delimiter=';'))
    report('export-csv-reviews',len(rows)==4 and rows[1][10]=='outdated' and all(len(i)==12 for i in rows))
    show_view(p,'metrics');click('#verify-metrics');report('metrics-balance','2 + 1 = 3' in t('#audit-result') and '5/5' in t('#audit-result'))
    with p.expect_download() as x:click('#export-json')
    bytefile=Path(x.value.path()).read_bytes(); saved=st();report('backup-round-trip-start',json.loads(bytefile)==saved)
    show_view(p,'about');click('#reset-data');show_view(p,'metrics');report('audit-clear-after-reset','2 + 1 = 3' not in t('#audit-result'),t('#audit-result'));show_view(p,'about')
    l('#import-json').set_input_files({'name':'demo.json','mimeType':'application/json','buffer':bytefile});p.wait_for_timeout(60)
    report('backup-recovered',st()==saved);p.reload();report('backup-recovery-sticks',st()==saved)
    show_view(p,'about');l('#import-json').set_input_files({'name':'demo.json','mimeType':'application/json','buffer':b'{"version":1}'});p.wait_for_timeout(80)
    report('invalid-backup-retains-data',st()==saved and 'Ошибка' in t('#notice'))
    l('#simulate-failure').check();click('[data-view=analysis]');click('[data-status=dismissed]');report('simulated-write-failure-keeps-state',st()==saved and 'не сохранены' in t('#notice'))
def case2(p,l,click,fill,t,st):
    click('[data-view=documents]');click('#kb-details summary')
    first={'text':'Самостоятельная отмена оплаченного заказа доступна в течение 60 минут после оплаты.','title':'Новый учебный пример','source-url':'https://example.invalid/wiki/42','scope':'Только вымышленные заказы','version':'v1','effective':'2026-12-01T09:00','zone':'+03:00'}
    def fill_kb(values):
        if not l('#kb-details').evaluate('e=>e.open'):click('#kb-details summary')
        for k,v in values.items():fill('#kb-'+k,v)
    fill_kb(first)
    click('#kb-check');report('kb-preview-not-persisted',not st().get('kbVersions') and not l('#kb-confirm').is_disabled())
    fill('#kb-title','Уточнённая инструкция');report('kb-edit-invalidates-preview',not l('#kb-preview').is_visible());fill('#kb-title',first['title']);click('#kb-check');click('#kb-confirm')
    report('kb-before-activation',len(st()['documents'])==5 and st()['kbVersions'][0]['status']=='pending')
    click('[data-kb-active]'); report('kb-active-inclusive',len(st()['documents'])==6 and st()['kbVersions'][0]['status']=='active')
    fill_kb(first)
    click('#kb-check');report('kb-duplicate-blocked',l('#kb-preview').is_visible() and l('#kb-confirm').is_disabled() and 'уже сохранена' in t('#kb-rows'))
    revised='Отмена оплаченного заказа доступна в течение 20 минут.'
    fill('#kb-text',revised);click('#kb-check');report('kb-same-version-change-blocked',l('#kb-preview').is_visible() and l('#kb-confirm').is_disabled() and 'Конфликт' in t('#kb-rows') and st()['documents'][-1]['body']==first['text'])
    click('#kb-cancel');click('[data-view=analysis]');click('#analyze');report('kb-active-matches',st()['runs'][0]['scanned']==6 and any(x['docTitle']==first['title'] and x['kind']=='old_value' for x in st()['runs'][0]['findings']))
    click('[data-view=documents]');fill_kb({**first,'text':revised,'version':'v2','effective':'2026-12-02T09:00'});click('#kb-check');click('#kb-confirm');click('[data-kb-active]');s=st()
    report('kb-revision-v1-archived-v2-active',len(s['documents'])==6 and [k['status'] for k in s['kbVersions']]==['archived','active'] and s['documents'][-1]['sourceVersion']=='v2')
    report('kb-historical-snapshot-preserved',s['runs'][0]['corpus'][-1]['body']==first['text'])
    click('[data-view=analysis]');click('#analyze');report('kb-changed-must-reanalyze',len(st()['runs'])==2 and st()['runs'][0]['corpus'][-1]['sourceVersion']=='v2')
    click('[data-view=documents]');fill_kb({**first,'text':revised,'version':'v3','effective':'2099-12-02T09:00'});click('#kb-check');click('#kb-confirm');click('[data-kb-active]');report('kb-future-blocked',st()['kbVersions'][-1]['status']=='pending' and len(st()['documents'])==6)
    p.reload();click('[data-view=documents]');report('kb-persistence-after-reload',[v['status'] for v in st()['kbVersions']]==['archived','active','pending'])
def case3(p,l,click,fill,t,st):
    click('[data-view=documents]');click('.kb-disclosure:has(#kb-file)>summary')
    page={'title':'Пример','text':'Это только учебные данные.','sourceUrl':'https://example.invalid/wiki/first','version':'01','effectiveFrom':'2026-01-01T01:00+08:00'}
    def upload(pages,extras={}):
      payload=json.dumps({'format':'ruleshift-kb-v1','pages':pages,**extras}).encode()
      file={'name':'demo.json','mimeType':'application/json','buffer':payload}
      l('#kb-file').set_input_files(file);p.wait_for_timeout(90)
    upload([page,{**page,'text':'Иной текст'}]);report('kb-mixed-conflict-all-blocked',l('#kb-confirm').is_disabled() and not st().get('kbVersions'))
    upload([page]*31);report('kb-row-limit',not l('#kb-preview').is_visible() and '30' in t('#kb-status'))
    upload([page],{'unknown':'v'});report('kb-unknown-format',not l('#kb-preview').is_visible())
    upload([{**page,'effectiveFrom':'2026-02-29T00:00:00Z'}]);report('kb-date-check',l('#kb-confirm').is_disabled())
    upload([{**page,'effectiveFrom':'2026-01-20T00:00:00+23:30'}]);report('kb-timezone-guard',l('#kb-confirm').is_disabled())
    upload([page,page]);click('#kb-confirm');report('kb-batch-internal-dedupe',len(st()['kbVersions'])==1)
    upload([page]);report('kb-batch-replay-blocked',l('#kb-confirm').is_disabled())
def case4(p,l,click,fill,t,st):
    click('.primary-nav a[href="appeals.html"]');click('[data-example=short]');report('appeal-not-required',l('#export').is_visible() and l('#copy').is_disabled() and l('#decision').get_attribute('data-status')=='not_required')
    l('#reviewed').check(); click('#copy');p.wait_for_timeout(75);clip=p.evaluate('navigator.clipboard.readText()');cells=clip.split('\t')
    report('appeal-copy-tsv-six-cells',len(cells)==6 and cells[:4]==['']*4 and cells[4]=='Повторное приветствие' and cells[5]==l('#preview').input_value(),clip[:100])
    l('#customerGreeted').select_option('yes');report('appeal-edit-invalidates-confirmed',not l('#export').is_visible() and not l('#reviewed').is_checked() and not l('#preview').input_value())
    click('[data-example=long]');report('appeal-qa-justified',l('#decision').get_attribute('data-status')=='required' and not l('#export').is_visible())
    l('#qa-fault').select_option('unnecessary');click('button[type=submit]');report('appeal-qa-inverse',l('#export').is_visible())
    click('[data-example=review]');report('appeal-conflicting-intervals',l('#decision').get_attribute('data-status')=='review' and not l('#export').is_visible())
    for key,c,r,f in [('exactly-30','10:00','10:29','10:30'),('beyond-30','10:00','10:35','10:36'),('bad-order','10:00','09:59','10:01'),('invalid-hour','25:00','10:29','10:30')]:
      for k,v in zip(['closeAt','returnedAt','firstAgentAt'],(c,r,f)):
          value='2026-12-15T'+v
          if v=='25:00':
              # A native local datetime field rejects impossible hours before they reach the engine.
              l('#'+k).evaluate("(e,v)=>{e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));}",value)
              assert l('#'+k).input_value()==''
          else:fill('#'+k,value)
      click('button[type=submit]');report('appeal-'+key,l('#decision').get_attribute('data-status')=='review' and not l('#export').is_visible())
    click('[data-example=short]');l('#transferred').select_option('');click('button[type=submit]');report('appeal-missing-fact',l('#decision').get_attribute('data-status')=='review' and not l('#export').is_visible())
    click('[data-example=short]')
    for k,v in zip(['closeAt','returnedAt','firstAgentAt'],('10:00','10:05','10:08')):fill('#'+k,'2026-12-15T'+v)
    fill('#appeal-timezone','+23:30')
    click('button[type=submit]');report('appeal-timezone-guard',l('#decision').get_attribute('data-status')=='review' and not l('#export').is_visible())
    click('button[type=reset]');report('appeal-reset',not l('#outcome').is_visible() and not l('#preview').input_value() and not l('#closeAt').input_value())
    p.get_by_role('navigation').get_by_text('Памятка',exact=True).click();report('appeal-return-to-product',l('#analyze').is_visible() and not st()['runs'])
def case5(p,l,click,fill,t,st):
    click('#unified-start summary');click('[data-queue-demo=K]');click('#analyze');report('queue-before-review-hidden',l('[data-queue-index]').count()==0)
    click('[data-status=outdated]');click('[data-queue-index]');l('#queue-failure').check();click('#queue-save');report('queue-simulated-failure','не создана' in t('#queue-status') and '0.' in t('#queue-count'))
    l('#queue-failure').uncheck();click('#queue-save');click('#queue-save');report('queue-dedupe','Дубль' in t('#queue-status') and '1.' in t('#queue-count'))
    click('#queue-close');p.reload();report('queue-persists-reload','1.' in t('#queue-count'))
    show_view(p,'about');click('#reset-data');p.reload();report('queue-cleared-after-reset','0.' in t('#queue-count'))
def case6(p,l,click,fill,t,st):
    click('#analyze');open_passport(p);click('[data-pass-demo]');fill('#transition-0','')
    def blocked():
        if not l('[data-shift]').count() or not l('[data-shift]').first.is_visible() or not l('[data-shift]').first.is_enabled():return True
        click('[data-shift]')
        if not l('#shift-draft').is_visible():return True
        result=l('#shift-copy').is_disabled()
        click('#shift-close')
        return result
    report('block-stale-passport',blocked());p.reload();fill('#new-policy','Самостоятельная отмена оплаченного заказа доступна в течение 10 минут после оплаты.');report('block-stale-policy',blocked())
    p.reload();open_passport(p);fill('#scope-0','Вымышленный тестовый заказ')
    if l('[data-status=outdated]').first.is_enabled():click('[data-status=outdated]')
    report('preserve-unsaved-on-review',l('#scope-0').input_value()=='Вымышленный тестовый заказ');p.reload()
    p2=tab(b,p.context);click('[data-view=documents]');fill('#doc-title','Пробная запись');fill('#doc-body','Условный пример.');click('#add-document')
    p2.wait_for_timeout(90)
    if p2.locator('[data-status=dismissed]').first.is_enabled():p2.locator('[data-status=dismissed]').first.click()
    report('no-stale-write-two-tabs',len(st()['documents'])==6,len(st()['documents']))
if __name__=='__main__':
  with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=CHROME); print(b.version,str(base))
    for i,fun in enumerate([case1,case2,case3,case4,case5,case6]):section('group'+str(i+1),fun)
    report('no-unhandled-page-errors',not pageerrors,pageerrors[:4])
    report('no-other-network-requests',all(x.startswith((url,'blob:'+url)) for x in urls),urls)
    b.close(); server.shutdown()
    if os.environ.get('REPORT_JSON'):
        Path(os.environ['REPORT_JSON']).write_text(json.dumps(testResults,ensure_ascii=False,indent=2))
    print('TOTAL',len(testResults),'PASS',sum(x['pass'] for x in testResults),'FAIL',[x['id'] for x in testResults if not x['pass']])
    if any(not x['pass'] for x in testResults):
        raise SystemExit(1)
