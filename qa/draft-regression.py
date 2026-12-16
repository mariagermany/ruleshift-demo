from pathlib import Path
import os, subprocess, socket, sys, time
from playwright.sync_api import sync_playwright

def expect(got, want):
    assert got == want, (got,want)

root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
with socket.socket() as address:
    address.bind(('127.0.0.1',0))
    port=address.getsockname()[1]
server=subprocess.Popen(['python','-B','-m','http.server',str(port),'--bind','127.0.0.1','--directory',str(root)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('CHROME'),args=['--no-sandbox'])
        page=browser.new_page()
        page.set_default_timeout(4000)
        for _ in range(30):
            try:
                page.goto(f'http://127.0.0.1:{port}/')
                break
            except Exception:
                time.sleep(.1)
        failures=[]
        def check(label, fn):
            try:
                fn()
                print("PASS",label)
            except Exception as e:
                failures.append(label)
                print("FAIL",label,repr(e))

        page.locator('#analyze').click()
        page.locator('#passport-0').click()
        page.locator('[data-pass-demo]').click()
        page.locator('[data-shift]').click()
        check("Confirmed memo copy remains available",lambda: expect(page.locator('#shift-copy').is_enabled(),True))
        page.locator('#shift-close').click()
        page.locator('#transition-0').fill('')
        page.locator('[data-shift]').click()
        check("Unsaved passport blocks stale copy and focuses Save",lambda: expect(
            not page.locator('#shift-draft').is_visible() and not page.locator('#shift-copy').is_visible() and
            page.evaluate("document.activeElement.matches('form[data-passport] button[type=submit]')"),True))
        page.locator('[data-status=outdated]').first.click()
        check("Review preserves unsaved transition",lambda: expect(page.locator('#transition-0').input_value(),''))
        page.reload()
        page.locator('#new-policy').fill('Самостоятельная отмена оплаченного заказа доступна в течение 10 минут после оплаты.')
        page.locator('[data-shift]').click()
        check("Edited policy is compared without copying the old memo",lambda: expect(
            not page.locator('#shift-draft').is_visible() and not page.locator('#shift-copy').is_visible() and
            "10 минут" in page.locator('.shift-diff').first.text_content(),True))
        page.reload()
        check("After reload restored input matches the new saved run",lambda: expect('10 минут' in page.locator('#new-policy').input_value(),True))
        if failures:
            raise AssertionError(f'{len(failures)} failed: {failures}')
finally:
    server.terminate()
    server.wait()
