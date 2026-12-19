#!/usr/bin/env python3
"""Checks for the pages _gen_trailpages.py writes: the 41 trail pages, trails.html,
how-many-steps.html and sitemap.xml.

The numbers are recomputed HERE from pricing.json and trails/<id>.json with fractions, not with
the generator's own functions, and then compared with what the pages say. A test that asked the
generator for its own answer would agree with it whatever it printed.

Run from this folder:  python -m pytest test_gen_trailpages.py -q
Add -s to print all 41 titles and H1s for a read-through.
"""
import gzip
import html
import json
import os
import re
import sys
from fractions import Fraction
from math import ceil

import pytest

WEB = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(WEB)
sys.path.insert(0, WEB)
import _gen_trailpages as g  # noqa: E402

SITE = "https://watchwalks.com"
STRIDE_M = Fraction(72, 100)


def read(rel):
    return open(os.path.join(WEB, rel), encoding="utf-8").read()


def visible(page):
    """The text a reader sees: no comments, scripts, styles or tags."""
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))


def jsonld(page):
    return [json.loads(b.replace("<\\/", "</")) for b in
            re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', page, flags=re.S)]


def one(pattern, page):
    found = re.findall(pattern, page, flags=re.S)
    assert len(found) == 1, f"expected one match for {pattern!r}, found {len(found)}"
    return found[0]


# ── the data, read without the generator's arithmetic ────────────────────────────────────────────
PRICING = json.load(open(os.path.join(ROOT, "pricing.json"), encoding="utf-8"))
TRAIL_IDS = sorted(set(PRICING["trails"]) | set(PRICING["free"]))


def facts(tid):
    ms = json.load(open(os.path.join(ROOT, "trails", tid + ".json"), encoding="utf-8"))["milestones"]
    km = Fraction(str(ms[-1]["km"]))
    return {
        "km": km,
        "steps": ceil(km * 1000 / STRIDE_M),
        "days": ceil(km * 1000 / (5000 * STRIDE_M)),
        "days_slow": ceil(km * 1000 / (3000 * STRIDE_M)),
        "landmarks": len(ms),
        "places": len(ms) - 1,
        "ms": ms,
    }


@pytest.fixture(scope="module")
def cat():
    return {t["id"]: t for t in g.catalogue()}


@pytest.fixture(scope="module")
def pages(cat):
    return {tid: read(f"trails/{t['slug']}.html") for tid, t in cat.items()}


def all_generated(cat):
    return [f"trails/{t['slug']}.html" for t in cat.values()] + ["trails.html", "how-many-steps.html"]


# ── count ────────────────────────────────────────────────────────────────────────────────────────
def test_41_pages_and_that_is_paid_plus_free(cat):
    on_disk = sorted(f for f in os.listdir(os.path.join(WEB, "trails")) if f.endswith(".html"))
    assert len(on_disk) == len(PRICING["trails"]) + len(PRICING["free"]) == 41
    assert sorted(cat) == TRAIL_IDS
    assert on_disk == sorted(t["slug"] + ".html" for t in cat.values())
    assert PRICING["free"] == ["inca-trail"]


# ── titles, descriptions, head ───────────────────────────────────────────────────────────────────
def test_titles_and_h1s_print_and_fit(cat, pages):
    print()
    for tid, t in cat.items():
        title = html.unescape(one(r"<title>(.*?)</title>", pages[tid]))
        h1 = html.unescape(one(r"<h1>(.*?)</h1>", pages[tid]))
        print(f"  {len(title):2d}  {title}  ||  {h1}")
        assert "Virtual" in title and len(title) <= 60, title
        # The brand closes every title (fix wave B, 19 December 2026). "from home" is in the h1.
        assert title.endswith(f"{int(facts(tid)['km']):,} km | Watch Walks")
        assert h1.startswith("Walk ") and h1.endswith("from home")


def test_titles_and_descriptions_are_unique_and_within_length(cat):
    titles, descs = {}, {}
    for rel in all_generated(cat):
        page = read(rel)
        title = html.unescape(one(r"<title>(.*?)</title>", page))
        desc = html.unescape(one(r'<meta name="description" content="(.*?)">', page))
        assert len(title) <= 60, (rel, len(title))
        assert 50 <= len(desc) <= 155, (rel, len(desc), desc)
        assert title not in titles, f"{rel} and {titles.get(title)} share a title"
        assert desc not in descs, f"{rel} and {descs.get(desc)} share a description"
        titles[title], descs[desc] = rel, rel


def test_head_of_every_generated_page(cat):
    for rel in all_generated(cat):
        page = read(rel)
        assert len(re.findall(r"<h1[ >]", page)) == 1, rel
        assert one(r'<link rel="canonical" href="(.*?)">', page) == f"{SITE}/{rel}"
        assert one(r'<meta property="og:url" content="(.*?)">', page) == f"{SITE}/{rel}"
        title = one(r"<title>(.*?)</title>", page)
        assert one(r'<meta property="og:title" content="(.*?)">', page) == title
        assert one(r'<meta property="og:description" content="(.*?)">', page) == \
            one(r'<meta name="description" content="(.*?)">', page)
        assert one(r'<meta property="og:image:alt" content="(.*?)">', page)
        assert '<meta name="apple-itunes-app" content="app-id=6787276123">' in page
        og = one(r'<meta property="og:image" content="(.*?)">', page)
        assert og.startswith(SITE + "/")
        from PIL import Image
        with Image.open(os.path.join(WEB, og[len(SITE) + 1:])) as im:
            assert im.size == (1200, 630), (rel, og, im.size)


def test_each_trail_has_its_own_share_image(cat, pages):
    for tid, t in cat.items():
        og = one(r'<meta property="og:image" content="(.*?)">', pages[tid])
        assert og == f"{SITE}/img/og/{t['slug']}.jpg"


# ── the numbers ──────────────────────────────────────────────────────────────────────────────────
def test_the_two_fixed_examples():
    inca, camino = facts("inca-trail"), facts("camino")
    assert (inca["steps"], inca["days"], inca["days_slow"], inca["places"]) == (59723, 12, 20, 11)
    assert camino["steps"] == 1083334
    assert g.steps_for(43) == 59723 and g.days(43) == 12 and g.days(43, 3000) == 20 and g.days(36) == 10


def test_generator_arithmetic_matches_fractions_for_every_trail(cat):
    for tid, t in cat.items():
        f = facts(tid)
        assert (t["km"], t["steps"], t["days"], t["days_slow"], t["n"], t["places"]) == \
            (f["km"], f["steps"], f["days"], f["days_slow"], f["landmarks"], f["places"]), tid


def test_page_numbers_match_the_trail_data(cat, pages):
    for tid, t in cat.items():
        f, page = facts(tid), pages[tid]
        km = f"{int(f['km']):,}"
        text = visible(page)
        qa = dict(re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", page, flags=re.S))
        qa = {html.unescape(q): html.unescape(a) for q, a in qa.items()}
        assert len(qa) == 3, tid
        long_q, steps_q, days_q = list(qa)
        assert long_q == f"How long is {t['the']}?" and qa[long_q].startswith(f"{km} km, ")
        assert steps_q == f"How many steps is {t['the']}?"
        assert qa[steps_q] == f"About {f['steps']:,} steps at an average stride."
        assert days_q == "How long would it take with everyday steps?"
        ans = qa[days_q]
        assert ans.endswith(" at 3,000.") and " at 5,000 steps a day, or " in ans
        fast, slow = ans.split(" at 5,000 steps a day, or ")
        for part, n in ((fast, f["days"]), (slow, f["days_slow"])):
            assert (f"{n} days" in part) if n < 60 else (f"({n:,} days)" in part), (tid, ans)
        # the same three, word for word, in the structured data
        faq = [b for b in jsonld(page) if b["@type"] == "FAQPage"]
        assert len(faq) == 1
        assert [(q["name"], q["acceptedAnswer"]["text"]) for q in faq[0]["mainEntity"]] == list(qa.items())
        # first line, heading, list, description, the arrival block
        assert f"{km} km" in html.unescape(one(r'<p class="lead">(.*?)</p>', page))
        assert one(r'<h2 id="landmarks">(.*?)</h2>', page) == f"{f['places']} places you arrive at"
        assert len(re.findall(r'<li class="lm"', page)) == f["landmarks"]
        desc = html.unescape(one(r'<meta name="description" content="(.*?)">', page))
        assert f"Walk all {km} km of {t['the']} from home" in desc and f"{f['landmarks']} landmarks" in desc
        assert one(r'<main[^>]*data-arrive data-km="([\d.]+)"', page) == str(int(f["km"]))
        fallback = html.unescape(one(r"<p class=\"arrive-answer\" data-arrive-fallback>(.*?)</p>", page))
        assert fallback.startswith("At 5,000 steps a day ") and fallback.endswith(f"in {g.span(f['days'])}.")
        assert "Days are rounded up" in text


def test_every_landmark_day_is_recomputed(cat, pages):
    for tid in cat:
        f = facts(tid)
        rows = re.findall(r'<li class="lm" id="[^"]+"(?: data-km="([\d.]+)")?>(.*?)</li>', pages[tid], flags=re.S)
        assert len(rows) == len(f["ms"])
        for (km_attr, body), m in zip(rows, f["ms"]):
            km = Fraction(str(m["km"]))
            if km == 0:
                assert not km_attr and "data-arrive-day" not in body
                continue
            assert Fraction(km_attr) == km, (tid, m["name"])
            day = ceil(km * 1000 / (5000 * STRIDE_M))
            assert f"<span data-arrive-day>Day {day:,}</span>" in body, (tid, m["name"])


def test_span_words_match_arrive_js():
    assert [g.span(n) for n in (1, 12, 48, 59, 60, 217, 700, 730, 983)] == \
        ["1 day", "12 days", "48 days", "59 days", "about 2 months", "about 7 months", "about 23 months",
         "about 2 years", "about 2 years 8 months"]
    js = read("arrive.js")
    assert "n < 60" in js and "30.44" in js and "months < 24" in js, "arrive.js changed its span rule"


def test_steps_hub_rows_match_the_data(cat):
    page = read("how-many-steps.html")
    rows = re.findall(r'<tr data-km="(\d+)"><th scope="row"><a href="trails/([a-z0-9-]+)\.html">.*?</th>'
                      r"<td>([\d,]+) km</td><td>([\d,]+)</td><td><span data-arrive-days>([\d,]+)</span> days</td></tr>",
                      page)
    assert len(rows) == 41
    byslug = {t["slug"]: tid for tid, t in cat.items()}
    for km_attr, slug, km, steps, days in rows:
        f = facts(byslug[slug])
        assert int(km_attr) == f["km"] == int(km.replace(",", ""))
        assert int(steps.replace(",", "")) == f["steps"] and int(days.replace(",", "")) == f["days"]
    assert [int(r[0]) for r in rows] == sorted(int(r[0]) for r in rows)
    faq = one_block(page, "FAQPage")
    assert len(faq["mainEntity"]) == 5
    for q, tid in zip(faq["mainEntity"], g.HUB_FAQ_IDS):
        f = facts(tid)
        a = q["acceptedAnswer"]["text"]
        assert f"About {f['steps']:,} steps" in a and f"{int(f['km']):,} km" in a
        assert q["name"] in visible(page) and a in visible(page)
    assert one(r"<title>(.*?)</title>", page) == "How many steps to walk the Camino and 40 more trails"
    assert one(r"<h1>(.*?)</h1>", page) == "How many steps is each trail?"
    assert "Every trail in Watch Walks, in steps and in days. Change the number to your own." in page
    for col in ("Trail", "Length", "Steps", "Days at your pace"):
        assert f'<th scope="col">{col}</th>' in page


def one_block(page, kind):
    found = [b for b in jsonld(page) if b["@type"] == kind]
    assert len(found) == 1, kind
    return found[0]


def test_trails_index_cards_match_the_data(cat):
    page = read("trails.html")
    assert one(r"<title>(.*?)</title>", page) == "41 virtual trails to walk from home | Watch Walks"
    assert one(r"<h1>(.*?)</h1>", page) == "41 real trails, walked from home"
    cards = re.findall(r'<article class="tcard" data-trail="([a-z0-9-]+)".*?</article>', page, flags=re.S)
    assert sorted(cards) == TRAIL_IDS
    for m in re.finditer(r'<article class="tcard" data-trail="([a-z0-9-]+)".*?<div class="tc-body">(.*?)</article>',
                         page, flags=re.S):
        tid, body = m.group(1), m.group(2)
        f, t = facts(tid), cat[tid]
        assert f"<li><b>{int(f['km']):,}</b> km</li><li><b>{f['landmarks']}</b> landmarks</li>" in body
        assert f'<li class="tc-weeks">{g.span(f["days"])}</li>' in body
        assert f'href="trails/{t["slug"]}.html"' in body
        # Only the free trail carries a pill. The lead says once that the rest are bought once.
        assert ("Free" in body) == (tid in PRICING["free"]) and "Bought once" not in body
    assert "Each of the other 40 is bought once, with no subscription." in visible(page)
    items = one_block(page, "ItemList")
    assert items["numberOfItems"] == 41 and len(items["itemListElement"]) == 41
    assert "at 5,000 steps a day" in visible(page)


# ── structured data ──────────────────────────────────────────────────────────────────────────────
def test_structured_data_types(cat, pages):
    for tid, t in cat.items():
        blocks = jsonld(pages[tid])
        assert sorted(b["@type"] for b in blocks) == ["BreadcrumbList", "FAQPage"], tid
        assert "TouristTrip" not in pages[tid] and "HowTo" not in pages[tid]
        crumbs = one_block(pages[tid], "BreadcrumbList")["itemListElement"]
        assert [c["position"] for c in crumbs] == [1, 2, 3]
        assert crumbs[-1]["item"] == f"{SITE}/trails/{t['slug']}.html"
        for b in blocks:
            assert b["@context"] == "https://schema.org"
    assert sorted(b["@type"] for b in jsonld(read("how-many-steps.html"))) == ["BreadcrumbList", "FAQPage"]
    assert sorted(b["@type"] for b in jsonld(read("trails.html"))) == ["BreadcrumbList", "ItemList"]


# ── install block and campaign tags ──────────────────────────────────────────────────────────────
IOS = "https://apps.apple.com/app/apple-store/id6787276123?pt=129119775&amp;ct={tag}&amp;mt=8"
PLAY = ("https://play.google.com/store/apps/details?id=com.watchwalks.companion&amp;referrer="
        "utm_source%3Dwatchwalks.com%26utm_medium%3Dwebsite%26utm_campaign%3D{tag}")


def check_install(rel, page, tag, P):
    assert re.fullmatch(r"[a-z0-9_-]{1,26}", tag), tag
    assert page.count(f'href="{IOS.format(tag=tag)}"') >= 2, rel
    assert page.count(f'href="{PLAY.format(tag=tag)}"') >= 2, rel
    assert set(re.findall(r"[?;]ct=([^&\"]+)", page)) == {tag}, rel
    assert set(re.findall(r"utm_campaign%3D([^\"&]+)", page)) == {tag}, rel
    assert set(re.findall(r'data-ct="([^"]*)"', page)) == {tag}, rel
    assert page.count('<div class="install">') == 1 and page.count("img/badges/app-store.svg") == 1, rel
    assert page.count("img/badges/google-play.png") == 1 and page.count('class="install install-again"') == 1
    assert "Works with your phone alone. A watch is optional." in page
    assert f'<a class="btn-nav" data-store="auto" data-ct="{tag}" href="{P}get.html">' in page, rel
    assert "home_nav" not in page and 'target="_blank"' not in page[page.index("<main"):page.index("</main>")]
    assert '<p class="foot-legal">Apple, the Apple logo' in page
    # the scripts: at the end of the body, store.js with no defer, nothing from another host
    end = page[page.index("</footer>"):]
    assert f'<script src="{P}store.js"></script>' in end, rel
    scripts = re.findall(r'<script[^>]*\bsrc="([^"]+)"', end)
    assert scripts[-1] == f"{P}store.js", (rel, scripts)                 # store.js is the last script
    if f"{P}arrive.js" in scripts:
        assert scripts.index(f"{P}arrive.js") < scripts.index(f"{P}store.js"), rel
    for src in re.findall(r'<script[^>]*\bsrc="([^"]+)"', page):
        assert not re.match(r"(https?:)?//", src), (rel, src)
    # the first screen: the badges come before the map, the questions and the list
    first = page.index('<div class="install">')
    for later in ('class="tp-map"', '<section class="tp-qa">', '<section class="tp-lms">', '<section class="tcont">'):
        assert later not in page or first < page.index(later), (rel, later)


def test_install_block_and_tags_on_trail_pages(cat, pages):
    tags = set()
    for tid, t in cat.items():
        tag = "trail_" + t["slug"][:20]
        tags.add(tag)
        check_install(t["slug"], pages[tid], tag, "../")
        assert '<p class="install-lead">Walk this trail with your everyday steps.</p>' in pages[tid]
        if tid in PRICING["free"]:
            assert "The whole Inca Trail is free in the app." in pages[tid]
        else:
            assert ("is bought once in the app, with no subscription. The Inca Trail is free, so you can "
                    "arrive somewhere first.") in pages[tid]
    assert len(tags) == 41


def test_install_block_and_tags_on_hub_and_index():
    check_install("how-many-steps.html", read("how-many-steps.html"), "steps", "")
    check_install("trails.html", read("trails.html"), "trails", "")


def test_pages_work_with_javascript_off(cat, pages):
    for rel in all_generated(cat):
        page = read(rel)
        for href in re.findall(r'<a [^>]*data-store="(?:ios|android|auto)"[^>]*href="([^"]+)"', page):
            assert href.startswith("https://") or href.endswith("get.html"), (rel, href)
        assert "<noscript" not in page
    for tid in cat:
        assert "data-arrive-fallback" in pages[tid] and "<div data-arrive-live hidden>" in pages[tid]


# ── wording that must not appear ─────────────────────────────────────────────────────────────────
def test_no_price_stale_or_barred_wording(cat):
    stale = "in " + "review"
    pass_name = "Dead " + "Woman"
    for rel in all_generated(cat):
        text = visible(read(rel))
        assert not re.search(r"(?:[$£€]|\b(?:USD|AUD|US\$|A\$))\s?\d", text), rel
        assert stale not in text.lower(), rel
        assert pass_name not in read(rel), rel
        # The landmark stories and trail blurbs are the app's own text, shipped as they are. The
        # word rules are for the sentences this site writes around them.
        ours = visible(re.sub(r'<p class="(?:lm-story|tp-blurb|tc-blurb)">.*?</p>', " ", read(rel), flags=re.S)).lower()
        for word in ("unlock", "legendary", "conquer", "companion", "challenge", "coming soon"):
            assert word not in ours, (rel, word)
        assert "free trails" not in text.lower() and "any trail free" not in text.lower()


def test_no_cookies_analytics_or_third_party_loads(cat):
    for rel in all_generated(cat):
        page = read(rel)
        for needle in ("gtag(", "google-analytics", "googletagmanager", "document.cookie", "fbq(", "plausible",
                       "fonts.googleapis", "<iframe", "<form"):
            assert needle not in page, (rel, needle)
        for tag, url in re.findall(r'<(img|script|link|source)\b[^>]*?(?:src|href)="([^"]+)"', page):
            if tag == "link" and url.startswith(SITE):
                continue                      # the canonical link
            assert not re.match(r"(https?:)?//", url), (rel, tag, url)


# ── chrome ───────────────────────────────────────────────────────────────────────────────────────
def test_footer_sentence_equals_the_home_page_byte_for_byte(cat):
    want = one(r'<p class="foot-blurb">(.*?)</p>', read("index.html"))
    assert "We never see your steps." in want
    for rel in all_generated(cat):
        assert one(r'<p class="foot-blurb">(.*?)</p>', read(rel)) == want, rel


# ── links and images ─────────────────────────────────────────────────────────────────────────────
def test_every_internal_link_resolves(cat):
    for rel in all_generated(cat):
        page = read(rel)
        base = os.path.dirname(os.path.join(WEB, rel))
        ids = set(re.findall(r'\bid="([^"]+)"', page))
        for url in re.findall(r'\b(?:href|src)="([^"]+)"', page):
            if re.match(r"(https?:|mailto:|tel:)", url):
                continue
            path, _, frag = url.partition("#")
            path = path.split("?")[0]
            if not path:
                assert frag in ids, (rel, url)
                continue
            target = os.path.normpath(os.path.join(base, path))
            assert os.path.isfile(target), (rel, url)
            if frag and path.endswith(".html"):
                assert f'id="{frag}"' in open(target, encoding="utf-8").read(), (rel, url)


def test_internal_links_the_audit_asks_for(cat, pages):
    slugs = {t["slug"] for t in cat.values()}
    for tid, t in cat.items():
        page = pages[tid]
        rel_block = page[page.index('<section class="tp-rel">'):page.index("</main>")]
        linked = set(re.findall(r'<li><a href="([a-z0-9-]+)\.html">', rel_block))
        assert len(linked) == 3 and linked <= slugs - {t["slug"]}, tid
        assert 'href="../trails.html"' in rel_block and 'href="../how-many-steps.html"' in rel_block
    for rel in ("how-many-steps.html", "trails.html"):
        assert set(re.findall(r'href="trails/([a-z0-9-]+)\.html"', read(rel))) == slugs, rel
    assert 'href="how-many-steps.html"' in read("trails.html")
    assert 'href="trails.html"' in read("how-many-steps.html")
    home = read("index.html")
    assert 'href="how-many-steps.html"' in home and 'href="trails.html"' in home


def test_every_image_has_size_and_alt(cat):
    for rel in all_generated(cat):
        for img in re.findall(r"<img\b[^>]*>", read(rel), flags=re.S):
            assert re.search(r'\bwidth="\d+"', img) and re.search(r'\bheight="\d+"', img), (rel, img)
            assert re.search(r'\balt="', img), (rel, img)


def test_landmark_photographs(cat, pages):
    from PIL import Image
    seen = 0
    for tid, t in cat.items():
        page = pages[tid]
        figs = re.findall(r'<figure class="lm-shot">\s*<img src="\.\./(img/landmarks/[^"]+)" width="(\d+)" '
                          r'height="(\d+)" loading="lazy"\s+decoding="async" alt="([^"]+)">\s*'
                          r"<figcaption>Photo: (.+?)</figcaption>", page, flags=re.S)
        assert len(figs) == page.count('class="lm-shot"'), tid
        for src, w, h, alt, credit in figs:
            seen += 1
            path = os.path.join(WEB, src)
            assert src.endswith(".webp") and os.path.getsize(path) <= 120_000, src
            assert os.path.isfile(os.path.splitext(path)[0] + ".jpg"), f"{src}: the source JPEG is gone"
            assert alt.strip() and credit.strip(), src
        if figs:
            with Image.open(os.path.join(WEB, figs[0][0])) as im:
                assert im.size == (int(figs[0][1]), int(figs[0][2])) and im.width <= 800
    assert seen > 800
    assert pages["inca-trail"].count('class="lm-shot"') == 11


# ── weight ───────────────────────────────────────────────────────────────────────────────────────
def loaded_bytes(rel, page):
    """Every file the page loads after a full scroll, at its size on disk. A photograph inside a
    closed <details> is not rendered, so a lazy image there is not fetched."""
    base = os.path.dirname(os.path.join(WEB, rel))
    scrolled = re.sub(r"<details\b.*?</details>", "", page, flags=re.S)
    urls = set(re.findall(r'<(?:img|script)\b[^>]*?src="([^"]+)"', scrolled))
    urls |= set(re.findall(r'<link rel="(?:stylesheet|icon)"[^>]*href="([^"]+)"', scrolled))
    total = len(page.encode("utf-8"))
    for u in urls:
        total += os.path.getsize(os.path.normpath(os.path.join(base, u.split("?")[0])))
    fonts = os.path.join(WEB, "fonts")
    total += sum(os.path.getsize(os.path.join(fonts, f)) for f in os.listdir(fonts))
    return total


def test_every_trail_page_is_1_mb_or_less_after_a_full_scroll(cat, pages):
    worst = max((loaded_bytes(f"trails/{t['slug']}.html", pages[tid]), t["slug"]) for tid, t in cat.items())
    print(f"\n  heaviest trail page: {worst[1]} at {worst[0]:,} bytes")
    assert worst[0] <= 1_000_000, worst
    at = loaded_bytes("trails/appalachian-trail.html", pages["appalachian"])
    print(f"  appalachian-trail: {at:,} bytes")
    assert at <= 1_000_000


def test_steps_hub_is_200_kb_or_less_as_sent():
    """GitHub Pages sends text files gzipped, so text is counted gzipped and images as they are."""
    page = read("how-many-steps.html")
    total = len(gzip.compress(page.encode("utf-8")))
    for u in set(re.findall(r'<(?:img|script)\b[^>]*?src="([^"]+)"', page)) | \
            set(re.findall(r'<link rel="(?:stylesheet|icon)"[^>]*href="([^"]+)"', page)):
        data = open(os.path.join(WEB, u.split("?")[0]), "rb").read()
        total += len(data) if u.split("?")[0].endswith((".png", ".webp", ".jpg")) else len(gzip.compress(data))
    fonts = os.path.join(WEB, "fonts")
    total += sum(os.path.getsize(os.path.join(fonts, f)) for f in os.listdir(fonts))
    print(f"\n  steps hub: {total:,} bytes as sent")
    assert total <= 200_000


# ── sitemap and robots ───────────────────────────────────────────────────────────────────────────
def indexable(rel):
    page = read(rel)
    if re.search(r'<meta\s+name="robots"\s+content="[^"]*noindex', page, flags=re.I):
        return False
    if re.search(r'<meta\s+http-equiv="refresh"', page, flags=re.I):
        return False
    canon = re.search(r'<link rel="canonical" href="([^"]+)"', page)
    own = SITE + "/" + ("" if rel == "index.html" else rel)
    return not canon or canon.group(1) == own


B5_SITEMAP = ["", "trails.html", "how-many-steps.html", "virtual-walking-challenges.html", "get.html", "faq.html",
              "compatibility.html", "setup-apple.html", "setup-garmin.html", "setup-wearos.html"]
# Owner ruling O12, 19 December 2026: the legal pages are listed again.
LEGAL_SITEMAP = ["privacy.html", "terms.html", "delete-account.html", "contact.html", "attribution.html"]


def test_sitemap_is_the_b5_list_and_the_trail_pages_and_nothing_else(cat):
    locs = re.findall(r"<loc>(.*?)</loc>", read("sitemap.xml"))
    want = ([f"{SITE}/{f}" for f in B5_SITEMAP + LEGAL_SITEMAP]
            + [f"{SITE}/trails/{t['slug']}.html" for t in cat.values()])
    assert len(locs) == 56 and len(set(locs)) == 56
    assert locs == want
    assert [f for f, _ in g.SITEMAP_CORE] == B5_SITEMAP + LEGAL_SITEMAP
    # the pages that were never meant to be listed
    for f in ("join-apple.html", "join-garmin.html", "join-wearos.html", "coming-soon.html", "thanks.html",
              "_og.html", "links.html"):
        assert f"{SITE}/{f}" not in locs, f
    for u in locs:
        rel = u[len(SITE) + 1:] or "index.html"
        assert os.path.isfile(os.path.join(WEB, rel)) and indexable(rel), u
    robots = read("robots.txt")
    assert "Allow: /" in robots and f"Sitemap: {SITE}/sitemap.xml" in robots
    assert "Disallow: /download/" in robots and "Deleted 2026-07-17" in robots
    assert "_og.html" not in robots and not os.path.exists(os.path.join(WEB, "_og.html"))


def test_a_new_page_cannot_enter_the_sitemap_by_itself(cat, tmp_path, monkeypatch):
    """Plant an indexable page nobody listed, in a copy of the site, and build the list there."""
    for f in B5_SITEMAP + LEGAL_SITEMAP:
        name = f or "index.html"
        (tmp_path / name).write_text(read(name), encoding="utf-8")
    (tmp_path / "brand-new-page.html").write_text(
        f'<!doctype html><title>x</title><link rel="canonical" href="{SITE}/brand-new-page.html">', encoding="utf-8")
    monkeypatch.setattr(g, "WEB", str(tmp_path))
    pages = g.sitemap_pages(list(cat.values()))
    assert len(pages) == 56
    assert not any("brand-new-page" in loc for loc, _ in pages)
    # the generator has no code path that reads the folder to build the list
    src = read("_gen_trailpages.py")
    body = src[src.index("def sitemap_pages"):src.index("def write_sitemap")]
    assert "listdir" not in body and "glob" not in body and "SITEMAP_NEVER" not in src


# ── photo credits ────────────────────────────────────────────────────────────────────────────────
def test_photo_credits_carry_no_address_and_no_camera(cat):
    assert g.clean_credit("fir0002 flagstaffotos [at] gmail.com Canon 20D + Canon 17-40mm f/4 L · Wikimedia Commons, GFDL 1.2") \
        == ("fir0002 · Wikimedia Commons", "GFDL 1.2")
    assert g.clean_credit("A Person someone@example.org · Wikipedia, CC BY 2.0") == ("A Person · Wikipedia", "CC BY 2.0")
    assert g.clean_credit("Phil Whitehouse from London, United Kingdom · Wikimedia Commons, CC BY 2.0") \
        == ("Phil Whitehouse from London, United Kingdom · Wikimedia Commons", "CC BY 2.0")
    with pytest.raises(SystemExit):
        g.clean_credit("someone@example.org · Wikimedia Commons, CC BY 2.0")
    bad = re.compile(r"@|\[at\]|gmail|\b(?:" + g.CAMERA_MAKERS + r")\b|\d ?mm\b|f/\d|Camera location|Taken with", re.I)
    n = linked = 0
    for t in cat.values():
        page = read(f"trails/{t['slug']}.html")
        want = [m["photo"]["credit"] for m in t["ms"] if m["photo"]]
        caps = re.findall(r"<figcaption>Photo: (.*?)</figcaption>", page)
        assert len(caps) == len(want), t["slug"]
        for cap, credit in zip(caps, want):
            n += 1
            text = html.unescape(re.sub(r"<[^>]+>", "", cap))
            assert not bad.search(text), (t["slug"], text)
            head, licence = g.clean_credit(credit)
            assert text == f"{head}, {licence}", t["slug"]          # the author and the licence both survive
            if re.match(r"FAL|GFDL", licence):
                linked += 1
                assert f'<a href="{g.LICENCE_LINK[licence]}" rel="license">{licence}</a>' in cap, (t["slug"], cap)
            else:
                assert "<a " not in cap
    assert n == 875 and linked == 4


# ── the order guard on the two older generators ──────────────────────────────────────────────────
def test_the_older_generators_finish_with_the_trail_pages_step():
    import _gen_profiles as prof
    calls = []
    cmd = prof.rebuild_trail_pages(run=lambda c, **k: calls.append((c, k)))
    assert calls and calls[0][0] == cmd and cmd[-1].endswith("_gen_trailpages.py") and calls[0][1]["check"] is True
    for name in ("_gen_profiles.py", "_gen_trailmaps.py"):
        src = read(name)
        main = src[src.rindex('if __name__ == "__main__":'):]
        assert main.rstrip().endswith("rebuild_trail_pages()"), name          # the last thing it does
        assert "ORDER (2026-12)" in src[:2500], name                    # and the header says so
    # a failing trail pages step stops the older generator
    def boom(c, **k):
        raise RuntimeError("trail pages step failed")
    with pytest.raises(RuntimeError):
        prof.rebuild_trail_pages(run=boom)


def test_the_profile_generator_writes_days_not_rounded_weeks(cat):
    import _gen_profiles as prof
    d = {"trust": False, "st": {"maxM": 4215}}
    assert '<li class="tc-weeks">12 days</li>' in prof.stats_row(43, 11, d)
    for t in cat.values():
        assert f'<li class="tc-weeks">{g.span(t["days"])}</li>' in prof.stats_row(t["km"], t["n"], d), t["id"]
    src = read("_gen_profiles.py")
    assert "duration(km)}</li>" not in src


# ── the generator itself ─────────────────────────────────────────────────────────────────────────
def test_a_second_run_would_change_nothing(cat):
    """Render every page again in memory and compare it with the file. No file is written."""
    ts = list(cat.values())
    for t in ts:
        g.prepare_images(t, dry=True, no_photos=True)
    for t in ts:
        page = g.render_trail(t, ts, False, [])
        k = g.inline_photo_count(t, len(page.encode("utf-8")))
        if k < sum(1 for m in t["ms"] if m["photo"]):
            page = g.render_trail(t, ts, False, [], inline=k)
        assert page == read(f"trails/{t['slug']}.html"), t["slug"]
    assert g.render_hub(ts, False, []) == read("how-many-steps.html")
    assert g.render_index(ts, False, []) == read("trails.html")
    assert g.PAGE_CSS == read("trailpage.css")
    body = "\n".join(f"  <url><loc>{loc}</loc><priority>{pri}</priority></url>" for loc, pri in g.sitemap_pages(ts))
    assert read("sitemap.xml") == ('<?xml version="1.0" encoding="UTF-8"?>\n'
                                   '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                   + body + "\n</urlset>\n")


def test_the_generator_refuses_pages_it_does_not_own():
    for rel in ("index.html", "get.html", "links.html", "privacy.html", "styles.css", "store.js", "faq.html"):
        with pytest.raises(SystemExit):
            g.write_page(os.path.join(WEB, rel), "x", dry=True)
    g.write_page(os.path.join(WEB, "trails", "inca-trail.html"), "x", dry=True)   # owned, and dry
    assert not hasattr(g, "add_missing_canonicals")


def test_prose_overrides_stay_tied_to_the_data(cat):
    def words(s):
        return set(re.findall(r"\w{2,}", s.lower())) - {"the", "to", "of", "in", "by"}
    for tid, text in g.START_PROSE.items():
        assert words(text) & words(facts(tid)["ms"][0]["name"]), (tid, text)
    for tid, text in g.END_PROSE.items():
        t = cat[tid]
        assert words(text) & (words(t["destination"]) | words(facts(tid)["ms"][-1]["name"])), (tid, text)
    for table in (g.THE_NAME, g.TITLE_NAME, g.H1_OVERRIDE):
        for tid, text in table.items():
            assert words(text) & words(cat[tid]["name"]), (tid, text)
    for tid, t in cat.items():
        assert t["loop"] == (tid in g.LOOP_IDS or facts(tid)["ms"][0]["name"] == facts(tid)["ms"][-1]["name"])
