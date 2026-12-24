"""Optional QA: pip install playwright, then python scripts/check_browser.py.
Uses system Chromium. Local static server only; never submits the external form.
"""
import asyncio
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path('/tmp/morido-site-qa')
PAGES = ['index.html', 'privacy.html', 'column/column-01_souzoku-morido.html', 'column/column-02_gyousei-taio-gai.html', 'column/column-03_shiyuchi-dosha-hokai.html']

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

async def main():
    OUT.mkdir(exist_ok=True)
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_port}/'
    results = []
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
            for path in PAGES:
                for width in [320, 375, 390, 768, 1280]:
                    page = await browser.new_page(viewport={'width':width, 'height':844}, reduced_motion='reduce')
                    errors = []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    # Do not load external form or tracking resources during local visual QA.
                    await page.route('https://docs.google.com/**', lambda route: route.abort())
                    await page.goto(base+path, wait_until='domcontentloaded')
                    await page.wait_for_function("getComputedStyle(document.documentElement).getPropertyValue('--action-ink').trim() === '#142820'")
                    data = await page.evaluate('''() => ({width:innerWidth,scrollWidth:document.documentElement.scrollWidth,navHeight:document.querySelector('.topbar').offsetHeight,cta:document.querySelector('.topbar .btn')?.getBoundingClientRect().toJSON(),title:document.title})''')
                    assert data['scrollWidth'] <= width, (path,width,data)
                    assert not errors, (path,width,errors)
                    if data.get('cta'):
                        assert data['cta']['height'] >= 44, (path,width,'tap target')
                    if path == 'index.html':
                        if width <= 560:
                            assert await page.locator('.nav-links .btn').evaluate("(e)=>getComputedStyle(e).whiteSpace === 'nowrap'")
                            assert data['cta']['height'] <= 60, (path,width,'wrapped consultation CTA')
                        await page.keyboard.press('Tab')
                        assert await page.locator('.skip-link').evaluate('(e)=>document.activeElement===e')
                        await page.locator('.nav-links a[href="#form"]').click()
                        contact = page.locator('#consultation-heading')
                        await contact.scroll_into_view_if_needed()
                        assert await page.locator('#form a[href="tel:0428512076"]').is_visible()
                        assert await page.locator('#form a[href="mailto:info@jfepa.org"]').is_visible()
                        data['formHeadingTop'] = await contact.evaluate('(e)=>e.getBoundingClientRect().top')
                        if width == 390:
                            await page.screenshot(path=str(OUT/'contact-mobile.png'))
                        assert await page.locator('.embedded-form').get_attribute('open') is None
                        await page.locator('.embedded-form summary').click()
                        assert await page.locator('.embedded-form').evaluate('(e)=>e.open')
                        await page.goto(base+path)
                    if width == 390:
                        await page.screenshot(path=str(OUT/(Path(path).stem+'-mobile.png')))
                    results.append({'page':path,**data})
                    await page.close()
            await browser.close()
        (OUT/'browser-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
        print(f'PASS: {len(results)} page/viewport combinations; outputs: {OUT}')
    finally:
        server.shutdown()

if __name__ == '__main__':
    asyncio.run(main())
