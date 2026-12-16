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
        page=browser.new_page()
        page.set_default_timeout(4000)
        for _ in range(30):
            try:
                page.goto(f'http://127.0.0.1:{port}/')
                break
            except Exception:
                time.sleep(.1)
        page.on('dialog',lambda d:d.accept())
        def show_view(name):
            control=page.locator('[data-view='+name+']').first
            if not control.is_visible():
                page.locator('.secondary-nav summary').click()
            control.click()
        page.locator('#analyze').click()
        show_view('metrics')
        page.locator('#verify-metrics').click()
        assert 'Сверка пройдена' in page.locator('#audit-result').text_content()
        show_view('about')
        page.locator('#reset-data').click()
        show_view('metrics')
        assert page.locator('#audit-result').text_content()=='', page.locator('#audit-result').text_content()
        page.locator('#verify-metrics').click()
        assert 'Запусков пока нет' in page.locator('#audit-result').text_content()
        print('PASS reset removes stale successful verification result')
finally:
    server.terminate()
    server.wait()
