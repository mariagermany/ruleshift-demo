from pathlib import Path
import os, subprocess, socket, sys, time
from playwright.sync_api import sync_playwright

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
with socket.socket() as address:
    address.bind(('127.0.0.1',0))
    port=address.getsockname()[1]
server=subprocess.Popen(['python','-B','-m','http.server',str(port),'--bind','127.0.0.1','--directory',str(root)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('CHROME'),args=['--no-sandbox'])
        page=browser.new_context().new_page()
        page.set_default_timeout(4000)
        for _ in range(30):
            try:
                page.goto(f'http://127.0.0.1:{port}/')
                break
            except Exception:
                time.sleep(.1)
        page.on('dialog',lambda d:d.accept())
        page.locator('#analyze').click()
        stale=page.context.new_page()
        stale.goto(f'http://127.0.0.1:{port}/')
        page.locator('[data-view=documents]').click()
        page.locator('#doc-title').fill('New synthetic doc in first tab')
        page.locator('#doc-body').fill('An unrelated example for sequential tab regression.')
        page.locator('#add-document').click()
        assert page.get_by_text('New synthetic doc in first tab',exact=True).count()==1
        stale.locator('[data-status=outdated]').first.click()
        warned='другой вкладке' in stale.locator('#notice').text_content()
        stale.reload()
        stale.locator('[data-view=documents]').click()
        preserved=stale.get_by_text('New synthetic doc in first tab',exact=True).count()==1
        assert warned and preserved,(warned,preserved)
        stale.locator('[data-view=analysis]').click()
        stale.locator('[data-status=outdated]').first.click()
        assert stale.locator('[data-status=outdated]').first.get_attribute('aria-pressed')=='true'
        print('PASS stale second tab could not overwrite newer data; after reload its action succeeds')
finally:
    server.terminate()
    server.wait()
