"""Whole-site checks for watchwalks.com: links, the 404 page, icons, titles, the menu and overflow.

The first half reads the files. The second half serves the folder on a local port and drives a
headless Chromium that this test starts and closes itself (it never attaches to a browser that is
already running). Those tests skip when Playwright is not installed.

Run: python -m pytest test_site_crawl.py
"""
import functools
import http.server
import os
import re
import socket
import struct
import threading

import pytest

WEB = os.path.dirname(os.path.abspath(__file__))
SKIP_PAGES = {"links.html"}          # the owner's uncommitted page, not part of the release


def read(rel):
    with open(os.path.join(WEB, rel), encoding="utf-8") as f:
        return f.read()


def pages():
    top = sorted(f for f in os.listdir(WEB) if f.endswith(".html") and f not in SKIP_PAGES)
    trails = sorted("trails/" + f for f in os.listdir(os.path.join(WEB, "trails")) if f.endswith(".html"))
    return top + trails


def ids_of(text):
    return set(re.findall(r'\bid="([^"]+)"', text))


# ── read from the files ──────────────────────────────────────────────────────────────────────────
def test_no_link_points_at_a_missing_page_or_anchor():
    dead = []
    for rel in pages():
        text = re.sub(r"<!--.*?-->", "", read(rel), flags=re.S)
        base = os.path.dirname(rel)
        for href in re.findall(r'<a\b[^>]*\bhref="([^"]+)"', text):
            if re.match(r"(https?:|mailto:|tel:)", href):
                continue
            path, _, frag = href.partition("#")
            path = path.split("?")[0]
            if path.startswith("/"):                 # from the site root, as 404.html writes them
                target = path.lstrip("/") or "index.html"
            else:
                target = os.path.normpath(os.path.join(base, path)).replace(os.sep, "/") if path else rel
            if not os.path.exists(os.path.join(WEB, target)):
                dead.append(f"{rel}: {href} (no such file)")
            elif frag and target.endswith(".html") and frag not in ids_of(read(target)):
                dead.append(f"{rel}: {href} (no such anchor)")
    assert not dead, f"{len(dead)} dead link(s):\n" + "\n".join(dead[:20])


def test_the_404_page_exists_and_leads_back_into_the_site():
    page = read("404.html")
    # GitHub Pages serves 404.html for any missing address, at any depth, so every address on it
    # must start at the site root.
    for href in ["/", "/trails.html", "/get.html"]:
        assert f'href="{href}"' in page, f"404.html has no link to {href}"
    assert not re.search(r'(?:href|src)="(?!https?:|/|#|mailto:)', page), "404.html has a relative address"
    assert 'name="robots" content="noindex"' in page
    assert "We never see your steps." in page


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", f"{path} is not a PNG"
    return struct.unpack(">II", head[16:24])


def test_every_page_has_a_png_touch_icon():
    assert png_size(os.path.join(WEB, "apple-touch-icon.png")) == (180, 180)
    wrong = []
    for rel in pages():
        m = re.search(r'<link rel="apple-touch-icon"[^>]*href="([^"]+)"', read(rel))
        if not m or not m.group(1).endswith("apple-touch-icon.png"):
            wrong.append(rel)
    assert not wrong, f"{len(wrong)} page(s) without the PNG touch icon: {wrong[:8]}"


def test_trail_titles_end_with_the_brand():
    wrong = []
    for rel in pages():
        if rel.startswith("trails/"):
            title = re.search(r"<title>(.*?)</title>", read(rel)).group(1)
            if not title.endswith(" | Watch Walks") or len(title) > 60:
                wrong.append(f"{rel}: {title} ({len(title)})")
    assert not wrong, "\n".join(wrong)


def test_robots_carries_no_incident_note():
    robots = read("robots.txt")
    for word in ["debug", "stranded", "signature", "APK"]:
        assert word.lower() not in robots.lower(), f"robots.txt still mentions {word}"
    assert "Disallow: /download/" in robots and "Sitemap: https://watchwalks.com/sitemap.xml" in robots


def test_every_page_loads_the_script_that_closes_the_menu():
    missing = [rel for rel in pages()
               if 'class="mnav"' in read(rel) and not re.search(r'<script src="(?:\.\./|/)?store\.js"', read(rel))]
    assert not missing, f"pages with a menu and no store.js: {missing}"
    assert "closes on Escape for free" not in "".join(read(rel) for rel in pages()), (
        "a page still says the menu closes on Escape by itself. It does not.")


def test_the_first_trail_map_is_not_lazy():
    index = read("trails.html")
    first = re.search(r"<img\b[^>]*img/trailmaps/[^>]*>", index).group(0)
    assert 'loading="lazy"' not in first and 'fetchpriority="high"' in first, first


def test_the_trails_index_says_each_thing_once():
    text = re.sub(r"<[^>]+>", " ", read("trails.html"))
    assert len(re.findall(r"Inca Trail is free", text[:text.index("Start with the Inca Trail")])) == 1
    assert read("trails.html").count('<span class="tag">Bought once</span>') == 0
    assert len(re.findall(r'<a href="#region-[a-z-]+"', read("trails.html"))) >= 4


# ── driven in a browser ──────────────────────────────────────────────────────────────────────────
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def site():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Quiet, directory=WEB))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        b = p.chromium.launch(headless=True)      # its own browser, closed below
        yield b
        b.close()


def phone(browser, width=360):
    return browser.new_context(viewport={"width": width, "height": 780}, device_scale_factor=2,
                               is_mobile=True, has_touch=True)


SAMPLE = ["index.html", "get.html", "privacy.html", "terms.html", "delete-account.html", "faq.html",
          "how-many-steps.html", "trails.html", "setup-garmin.html", "404.html",
          "trails/inca-trail.html", "trails/camino-de-santiago.html"]


@pytest.mark.parametrize("width", [360, 390])
def test_no_page_scrolls_sideways_on_a_phone(site, browser, width):
    ctx = phone(browser, width)
    page = ctx.new_page()
    wide = []
    for rel in SAMPLE:
        page.goto(f"{site}/{rel}", wait_until="load")
        # Against the screen, not window.innerWidth: a phone browser widens its layout to fit
        # content that overflows, so innerWidth grows with the fault and hides it.
        over = page.evaluate("document.documentElement.scrollWidth") - width
        if over > 0:
            wide.append(f"{rel}: +{over}px")
    ctx.close()
    assert not wide, f"at {width}px: {wide}"


def test_the_days_column_fits_a_small_phone(site, browser):
    ctx = phone(browser, 360)
    page = ctx.new_page()
    page.goto(f"{site}/how-many-steps.html", wait_until="load")
    right = page.evaluate("Math.max(...[...document.querySelectorAll('.st tbody td:last-child')]"
                          ".map(td => td.getBoundingClientRect().right))")
    ctx.close()
    assert right <= 360, f"the Days column ends at {right}px on a 360px screen"


@pytest.mark.parametrize("rel", ["index.html", "privacy.html", "trails/inca-trail.html"])
def test_the_menu_closes_on_escape_outside_tap_and_link(site, browser, rel):
    ctx = phone(browser, 390)
    page = ctx.new_page()
    page.goto(f"{site}/{rel}", wait_until="load")
    is_open = "document.querySelector('details.mnav').open"
    page.click("details.mnav > summary")
    assert page.evaluate(is_open)
    page.keyboard.press("Escape")
    assert not page.evaluate(is_open), "Escape left the menu open"
    assert page.evaluate("document.activeElement.tagName") == "SUMMARY", "focus did not return to the button"
    page.click("details.mnav > summary")
    page.mouse.click(40, 600)
    assert not page.evaluate(is_open), "a tap outside left the menu open"
    if rel == "index.html":
        page.click("details.mnav > summary")
        page.click(".mnav-panel a[href='#how']")
        assert not page.evaluate(is_open), "choosing an in-page link left the menu open"
    ctx.close()


def test_a_bad_step_count_does_not_sit_beside_the_old_answer(site, browser):
    ctx = phone(browser, 390)
    page = ctx.new_page()
    page.goto(f"{site}/index.html", wait_until="load")
    page.fill("#steps", "abc")
    assert page.is_visible("[data-arrive-error]")
    assert not page.is_visible(".arrive [data-arrive-live] .arrive-answer"), "the old answer is still shown"
    page.fill("#steps", "3000")
    assert page.is_visible(".arrive [data-arrive-live] .arrive-answer")
    assert "3,000" in page.inner_text(".arrive [data-arrive-live] .arrive-answer")
    ctx.close()
