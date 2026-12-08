"""Optional Chromium smoke: pip install playwright && playwright install chromium."""
import argparse
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

from app import handler
from core import Store, fixtures

def check(executable=None, screenshots=None):
    with tempfile.TemporaryDirectory() as d, ThreadingHTTPServer(('127.0.0.1',0),BaseHTTPRequestHandler) as server:
        origin=f'http://127.0.0.1:{server.server_port}'
        server.RequestHandlerClass=handler(Store(Path(d)/'demo.sqlite3'),{x['id']:x for x in fixtures()},origin)
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=executable,args=['--disable-dev-shm-usage','--disable-gpu','--no-zygote'])
                desktop=browser.new_page(viewport={'width':1440,'height':960}, device_scale_factor=1)
                errors=[]
                desktop.on('pageerror',lambda error:errors.append(str(error)))
                desktop.goto(origin)
                item=desktop.get_by_role('button',name='INV-4102 Partial warehouse receipt')
                item.press('Enter')
                expect(desktop.get_by_role('heading',name='Partial warehouse receipt')).to_be_visible()
                expect(desktop.locator('#workspace')).to_be_focused()
                desktop.get_by_role('button',name='Run triage').press('Enter')
                expect(desktop.get_by_text('Ask receiving to confirm the outstanding quantity.')).to_be_visible()
                expect(desktop.get_by_label('Decision note')).to_be_focused()
                if screenshots:
                    desktop.screenshot(path=str(screenshots/'exception-review.png'),full_page=True,animations='disabled')
                desktop.get_by_role('button', name='Approve route').click()
                expect(desktop.get_by_label('Decision note')).to_be_focused()
                desktop.get_by_label('Decision note').fill('Warehouse to confirm the two outstanding units.')
                desktop.get_by_role('button',name='Approve route').press('Enter')
                expect(desktop.get_by_role('heading',name='Route approved')).to_be_visible()
                desktop.reload()
                desktop.get_by_role('button',name='INV-4102 · APPROVE Partial warehouse receipt').click()
                expect(desktop.get_by_text('Warehouse to confirm the two outstanding units.')).to_be_visible()
                desktop.get_by_text('Audit trail',exact=False).click()
                expect(desktop.get_by_text('approve ·',exact=False)).to_be_visible()
                if screenshots:
                    desktop.screenshot(path=str(screenshots/'audit-trail.png'),full_page=True,animations='disabled')
                mobile=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
                mobile.goto(origin)
                mobile.get_by_role('button',name='INV-4103 Duplicate supplier invoice').click()
                mobile.get_by_role('button',name='Run triage').click()
                expect(mobile.get_by_text('Hold this invoice and compare it with the earlier record.')).to_be_visible()
                assert mobile.evaluate('document.documentElement.scrollWidth === innerWidth'), 'Mobile overflows horizontally'
                assert not errors, errors
                browser.close()
                print('Chromium: desktop keyboard → triage → approve → reload → audit; mobile duplicate route and no overflow.')
        finally:
            server.shutdown()
            worker.join()

if __name__ == '__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--executable')
    args.add_argument('--screenshots',type=Path)
    opt=args.parse_args()
    check(opt.executable,opt.screenshots)
