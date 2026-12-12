"""Rebuild the two Open Graph images from og-machu-picchu.html.

    python src/og/render.py [--photo PATH] [--out DIR]

Needs Playwright (chromium) and Pillow. It serves the site folder on 127.0.0.1, opens the page at
1200 by 630, captures it, and writes img/home/og-machu-picchu.jpg and img/og-cover.png.

--photo  a larger copy of the Machu Picchu photograph to render from. Without it the page uses
         the 1200 px copy already in the site, which is a little softer.
--out    write the two images under this folder instead of the site, to look before replacing.
"""
import argparse, os, shutil, socket, subprocess, sys, time
from playwright.sync_api import sync_playwright
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(os.path.dirname(HERE))
PAGE = 'src/og/og-machu-picchu.html'
SITE_PHOTO = '../../img/home/machu-picchu-1200.webp'

ap = argparse.ArgumentParser()
ap.add_argument('--photo')
ap.add_argument('--out', default=WEB)
a = ap.parse_args()

tmp = []
page = PAGE
if a.photo:
    photo = os.path.join(HERE, 'tmp-photo' + os.path.splitext(a.photo)[1])
    shutil.copy(a.photo, photo)
    html = open(os.path.join(WEB, PAGE), encoding='utf-8').read()
    assert SITE_PHOTO in html
    alt = os.path.join(HERE, 'tmp-render.html')
    open(alt, 'w', encoding='utf-8').write(html.replace(SITE_PHOTO, os.path.basename(photo)))
    tmp = [photo, alt]
    page = 'src/og/tmp-render.html'

s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(port), '--bind', '127.0.0.1', '--directory', WEB],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.2)
shot = os.path.join(HERE, 'tmp-shot.png')
tmp.append(shot)
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 1200, 'height': 630})
        pg.goto('http://127.0.0.1:%d/%s' % (port, page), wait_until='networkidle')
        pg.wait_for_timeout(400)
        pg.screenshot(path=shot)
        b.close()
    im = Image.open(shot).convert('RGB')
    jpg = os.path.join(a.out, 'img', 'home', 'og-machu-picchu.jpg')
    png = os.path.join(a.out, 'img', 'og-cover.png')
    os.makedirs(os.path.dirname(jpg), exist_ok=True)
    im.save(jpg, 'JPEG', quality=84, optimize=True, progressive=True)
    im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).save(png, optimize=True)
    print(jpg, os.path.getsize(jpg)); print(png, os.path.getsize(png))
finally:
    srv.terminate()
    for f in tmp:
        if os.path.exists(f): os.remove(f)
