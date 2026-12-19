#!/usr/bin/env python3
"""Build the trail pages (trails/<slug>.html), the trails index (trails.html), the steps hub
(how-many-steps.html), trailpage.css and sitemap.xml. Package 2 of marketing/AUDIT_2026-12.md.

Each trail page answers "could I walk this, and how long would it take me", then sends the visitor
to the store. The wording is section C4 of the audit and the page rules are section B5.

READ BEFORE CHANGING ANYTHING HERE:

1. EVERY NUMBER IS COMPUTED. pricing.json says which trails exist and which is free.
   trails/<id>.json gives each trail's length (its last milestone) and its landmarks. Steps, days
   and counts are worked out in catalogue() by the rules in INSTALL_BLOCK.md, and
   test_gen_trailpages.py recomputes them from the data and compares them with the pages. Do not
   type a number into a template.

2. ONE PACE. 5,000 steps a day at a 0.72 m stride is 3.6 km a day. Days are rounded up, and so
   are steps. arrive.js uses the same rule in the browser, and span() here prints the same words
   it does.

3. PHOTOGRAPHS. They are CC BY and CC BY-SA. Nothing is ever drawn over one. The source JPEG is
   copied unmodified, the page shows an 800 px WebP of it (a resize and a change of format), and
   the share image is a 1200 by 630 cut from its centre. The credit is in the <figcaption> under
   the image. A landmark whose manifest carries no credit is shown without its photograph.

4. A PHOTO IS PAIRED BY MANIFEST INDEX AND CHECKED AGAINST THE NAME, never by name alone. Four
   trails are loops that pass one town twice, and a name-keyed lookup once put the return-leg
   photograph on the outbound landmark. A mismatch drops the photo.

5. THE PASS IS NOT NAMED. A standing rule in this repo keeps the English name of the Inca Trail's
   high pass off marketing surfaces. See MARKETING_NAME and PROSE_SCRUB below, which also rewrite
   the three stories that use it.

6. THIS FILE WRITES ONLY ITS OWN PAGES. write_page() refuses any other path. The header, the
   footer and the install block are read from package 1's files and are not edited here.

7. COLOUR. Every colour is a styles.css token, so the dark theme works. The one literal is --tc,
   the trail's own colour from _trail_colors.py, used as a rule and never as text.

Usage:
    python _gen_trailpages.py              # build everything
    python _gen_trailpages.py --dry        # write nothing, report what it would do
    python _gen_trailpages.py --no-photos  # pages only, write no image files
    python _gen_trailpages.py --strict     # abort if a generated sentence fails slopcheck
    python -m pytest test_gen_trailpages.py -q
"""
import argparse
import html
import json
import os
import re
import shutil
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                       # C:\Users\jwden\WatchApps
WEB = HERE
OUTDIR = os.path.join(WEB, "trails")
PHOTODIR = os.path.join(WEB, "img", "landmarks")
TRAILJSON = os.path.join(ROOT, "trails")
ODR = os.path.join(ROOT, "watchwalks-ios", "Resources", "odr")
BUNDLED = os.path.join(ROOT, "watchwalks-ios", "Resources", "map", "milestones")   # packs shipped in the app
PRICING = os.path.join(ROOT, "pricing.json")
GEO = os.path.join(ROOT, "watchwalks-ios", "Core", "Sources", "WatchWalksCore", "TrailGeo.swift")
KT = os.path.join(ROOT, "watchwalks-android", "app", "src", "main", "java", "com", "watchwalks",
                  "companion", "data", "SampleData.kt")
MARKETING = os.path.join(ROOT, "marketing")
SITE = "https://watchwalks.com"
CSS_V = "v=20260717"          # the site's cache-buster. Do not change it here alone.
PAGE_CSS_V = "v=20261219"     # trailpage.css only. Change it when PAGE_CSS changes.

sys.path.insert(0, WEB)
sys.path.insert(0, MARKETING)
import _gen_profiles as prof            # the ONE pace. The cards print days by span(days(km)) below
from _trail_colors import C1 as TRAIL_COLOR
import slopcheck                        # the house copy checker

# See the module docstring. Display-only; the trail data keeps the real name.
MARKETING_NAME = {"Dead Woman's Pass": "Warmiwañusca"}

# ⚠️ RENAMING THE MILESTONE IS NOT ENOUGH, and this is the part `_gen_attribution.py` never had to
# solve: it prints names only, while these pages print the STORIES, and the name appears inside three
# of the Inca Trail's stories as well ("...the last open ground before Dead Woman's Pass"). Swapping
# the heading and leaving the prose would put the banned name on the page three times over, under a
# heading that no longer matched it. Order matters — the appositive form has to go first, or rule 2
# turns "Warmiwañusca — Dead Woman's Pass —" into "Warmiwañusca — Warmiwañusca —".
PROSE_SCRUB = [
    ("Warmiwañusca — Dead Woman's Pass — ", "Warmiwañusca "),
    ("Dead Woman's Pass", "Warmiwañusca"),
    ("Dead Woman's", "Warmiwañusca"),
]
# The names that must not survive onto a marketing surface, asserted after every substitution.
BANNED_ON_SITE = ["Dead Woman"]


def scrub(text):
    """Apply the display rules to a block of shipped prose, then PROVE the banned name is gone."""
    if not text:
        return text
    for a, b in PROSE_SCRUB:
        text = text.replace(a, b)
    for bad in BANNED_ON_SITE:
        if bad in text:
            raise SystemExit(f"a banned name survived the scrub — add a rule for it:\n  {text}")
    return re.sub(r"  +", " ", text)

CONTINENT = {
    "SOUTH_AMERICA": "South America", "NORTH_AMERICA": "North America", "EUROPE": "Europe",
    "ASIA": "Asia", "AFRICA": "Africa", "OCEANIA": "Oceania", "ANTARCTICA": "Antarctica",
}

# Milestone `type` -> the word a reader understands. The raw values are app enum names.
TYPE_WORD = {
    "start": "Start", "finish": "Finish", "pass": "Mountain pass", "summit": "Summit",
    "camp": "Camp", "water": "Water", "forest": "Forest", "bridge": "Bridge",
    "town": "Town", "landmark": "Landmark",
}

# ── data ─────────────────────────────────────────────────────────────────────────────────────────
def marketing_name(name):
    return MARKETING_NAME.get(name, name)


def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"['\u2019]", "", s).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def tile_keys():
    """trail id -> ODR pack key, read from the app's own table rather than kept as a second copy.

    ⚠️ Start AFTER the opening bracket: slicing from the type annotation cuts inside it and returns an
    empty map, which reads as "0 landmarks" rather than as a parse failure.
    """
    src = open(GEO, encoding="utf-8").read()
    marker = "tileKeys: [String: String] = ["
    body = src[src.index(marker) + len(marker):]
    body = body[:body.index("\n    ]")]
    return dict(re.findall(r'"([a-z0-9-]+)"\s*:\s*"([a-z0-9]+)"', body))


def _unescape_kt(s):
    return s.replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\")


def trails():
    """The 41 shipping trails, from the app's own registry. The site does not get to hold a second list."""
    kt = open(KT, encoding="utf-8").read()
    out = []
    for line in kt.splitlines():
        line = line.strip()
        if not line.startswith('Trail("'):
            continue
        m = re.match(r'Trail\("([a-z0-9-]+)",\s*"([^"]+)",\s*"([^"]*)",\s*(\d+),\s*"([^"]*)"(.*)', line)
        if not m:
            raise SystemExit("Trail(...) line did not parse — the registry shape changed:\n  " + line)
        rest = m.group(6)
        cont = re.search(r"continent\s*=\s*Continent\.([A-Z_]+)", rest)
        out.append({
            "id": m.group(1), "name": _unescape_kt(m.group(2)), "region": _unescape_kt(m.group(3)),
            "km": int(m.group(4)), "destination": _unescape_kt(m.group(5)),
            "free": "free = true" in rest,
            "continent": CONTINENT.get(cont.group(1), "") if cont else "",
        })
    return out


def blurbs():
    kt = open(KT, encoding="utf-8").read()
    blk = kt[kt.index("private val blurbs"):]
    blk = blk[:blk.index("\n    )")]
    return {k: _unescape_kt(v) for k, v in re.findall(r'"([a-z0-9-]+)"\s+to\s+"((?:[^"\\]|\\.)*)"', blk)}


def milestones(tid, packkey):
    """Every milestone on this trail, with its photograph resolved BY SLUG where one exists.

    A milestone with a photo but no credit is returned WITHOUT the photo — see the licence note at
    the top of this file. A milestone with no photo still gets its story; a milestone with neither
    still gets its name and its distance, because the route in order is itself useful.
    """
    tj = os.path.join(TRAILJSON, tid + ".json")
    if not os.path.exists(tj):
        return []
    raw = json.load(open(tj, encoding="utf-8")).get("milestones", [])

    # ⛔ HOW A PHOTO IS PAIRED TO A LANDMARK, AND WHY IT IS NOT BY NAME.
    # The manifest's `index` is the milestone's index in this same trail json — checked across all 38
    # packs, 0 mismatches — so the pairing is made on index and then VERIFIED against the name. A
    # mismatch drops the photo rather than guessing, because a page that names one place and shows
    # another is worse than a page with no picture.
    # Keying on the name alone looked equivalent and was not: four trails are LOOPS that pass through
    # the same town twice (Les Houches on the Tour du Mont Blanc, Longmire, Llámac, Tahoe City), the
    # manifest ships a SECOND photograph for the second visit under a `-2` slug, and a name-keyed dict
    # silently collapsed the pair — printing the return-leg photograph against the outbound landmark on
    # eight landmarks across four trails.
    photos = {}
    # A pack is either downloaded on demand (ODR) or shipped inside the app (the Inca Trail).
    mdir = None
    for cand in ([os.path.join(ODR, packkey, "milestones"), os.path.join(BUNDLED, packkey)] if packkey else []):
        if os.path.exists(os.path.join(cand, "manifest.json")):
            mdir = cand
            break
    if mdir:
        for e in json.load(open(os.path.join(mdir, "manifest.json"), encoding="utf-8")).get("milestones", []):
            i = e.get("index")
            if i is None or not e.get("image") or not (e.get("credit") or "").strip():
                continue
            i = int(i)
            if i >= len(raw) or raw[i].get("name") != e.get("name"):
                print(f"  ! {tid}: manifest index {i} is {e.get('name')!r} but the trail says "
                      f"{raw[i].get('name') if i < len(raw) else '<out of range>'!r}, photo dropped")
                continue
            src = os.path.join(mdir, e["image"])
            if os.path.exists(src):
                photos[i] = {"slug": e["slug"], "file": e["image"], "src": src, "dir": packkey,
                             "credit": e["credit"].strip(), "source": e.get("source", "")}

    out = []
    seen_anchor = {}
    for idx, m in enumerate(raw):
        real = m.get("name")
        if not real:
            continue
        shown = marketing_name(real)
        # A loop trail passes the same town twice, so the same anchor id would appear twice on the
        # page — invalid HTML, and the second JSON-LD url would point at the first landmark.
        anchor = slugify(shown)
        seen_anchor[anchor] = seen_anchor.get(anchor, 0) + 1
        if seen_anchor[anchor] > 1:
            anchor = f"{anchor}-{seen_anchor[anchor]}"
        p = photos.get(idx)
        out.append({
            "name": shown, "anchor": anchor, "km": m.get("km"),
            "type": m.get("type", ""), "story": scrub((m.get("story") or "").strip()),
            "lat": m.get("lat"), "lng": m.get("lng"), "photo": p,
        })
    return out


def image_size(path):
    """Real pixel dimensions, so the page reserves the space and nothing shifts as photos arrive."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


# ── the numbers (INSTALL_BLOCK.md section 2, with the coordinator's correction to the steps rule) ──
STRIDE_CM = 72            # one step, in centimetres. The app's fixed stride.
PACE = 5000               # the one stated pace
PACE_SLOW = 3000
assert abs(prof.KM_PER_DAY - PACE * STRIDE_CM / 100000) < 1e-9, "the site has two paces again"


def days(km, steps=PACE):
    """Whole days, ROUNDED UP, in whole centimetres so 36 km at 5,000 steps is 10 and never 11."""
    return -(-round(km * 100000) // (steps * STRIDE_CM))


def steps_for(km):
    """Steps to walk the trail, ROUNDED UP: 43 km is 59,723 steps, the step that crosses the line."""
    return -(-round(km * 100000) // STRIDE_CM)


def span(n):
    """The same words arrive.js prints: "12 days", "about 7 months", "about 2 years 8 months"."""
    if n < 60:
        return f"{n} day" if n == 1 else f"{n} days"
    months = int(n / 30.44 + 0.5)          # Math.round, never Python's banker's rounding
    if months < 24:
        return f"about {months} months"
    y, m = divmod(months, 12)
    return f"about {y} years" + (f" {m} month" + ("" if m == 1 else "s") if m else "")


def span_bare(n):
    s = span(n)
    return s[6:] if s.startswith("about ") else s


def span_with_days(n):
    """"12 days", or "7 months (217 days)" once the span stops being a day count."""
    return span_bare(n) if n < 60 else f"{span_bare(n)} ({n:,} days)"


# ── names in sentences ───────────────────────────────────────────────────────────────────────────
_THE_ENDINGS = ("Trail", "Track", "Way", "Route", "Circuit", "Road", "Traverse", "Pilgrimage")


def with_article(name):
    """Whether the name takes "the". Checked by eye against all 41, because "into the Route 66" and
    "into the Walk the Nile" are what you get for guessing, on 41 pages at once."""
    if name.startswith(("The ", "Walk ", "Last Degree")):
        return name
    if name.startswith(("Camino", "Length of", "Tour du")):
        return "the " + name
    if "(" in name:
        return name
    if name.endswith(_THE_ENDINGS):
        return "the " + name
    return name


def eyebrow(t):
    """Continent and region, unless they are the same word.

    ⚠️ Antarctica is both, and the page shipped "ANTARCTICA - ANTARCTICA" until a screenshot showed it.
    """
    c, r = t["continent"] or "", t["region"] or ""
    if not c or c.lower() == r.lower():
        return r or c or "Trail"
    return f"{c} \u00b7 {r}"


# The trail's name as it sits in the middle of a sentence ("Walk {the} from home"). The default is
# with_article(); these are the names that rule gets wrong.
THE_NAME = {
    "nile": "the Nile",
    "gr20": "the GR20",
    "long-trail": "the Long Trail",
    "kumano-kodo": "the Kumano Kodo",
    "kungsleden": "Kungsleden",
    "south-pole-last-degree": "the Last Degree to the South Pole",
    "gr-r2": "the GR R2 across Réunion",
    "torres-del-paine-w": "the Torres del Paine O Circuit",
    "kilimanjaro": "Kilimanjaro by the Machame Route",
    "kilimanjaro-lemosho": "Kilimanjaro by the Lemosho Route",
    "mount-kenya": "Mount Kenya by the Chogoria Route",
}
# The name inside "Virtual {x} walk: {km} km from home", where the full name breaks the title.
TITLE_NAME = {
    "nile": "Nile",
    "australian-alps": "Australian Alps",
    "kungsleden": "Kungsleden",
    "long-trail": "Long Trail",
    "south-pole-last-degree": "South Pole Last Degree",
    "gr-r2": "GR R2 Réunion",
    "torres-del-paine-w": "Torres del Paine O Circuit",
    "kilimanjaro": "Kilimanjaro Machame Route",
    "kilimanjaro-lemosho": "Kilimanjaro Lemosho Route",
    "mount-kenya": "Mount Kenya Chogoria Route",
}
H1_OVERRIDE = {
    "kungsleden": "Walk Kungsleden, the King's Trail, from home",
}
# The first milestone and the destination as they read after "from" and "to". Each one is the data
# name with an article added or a qualifier dropped. test_gen_trailpages.py checks that every entry
# still shares a word with the name in the trail data, so none can drift into invention.
START_PROSE = {
    "pacific-crest": "the Southern Terminus",
    "route-66": "the Begin Sign in Chicago",
    "inca-road": "the Plaza de Armas in Cusco",
    "larapinta-trail": "the Old Telegraph Station",
    "long-trail": "the Massachusetts–Vermont line",
    "south-pole-last-degree": "the 89°S start camp",
    "bibbulmun": "Kalamunda",
    "shikoku": "Ryozenji, Temple 1",
    "jordan-trail": "Umm Qais",
    "routeburn-track": "the Routeburn Shelter",
    "atlas-traverse": "the Aït Bougmez Valley",
}
END_PROSE = {
    "long-trail": "the Canadian border",
    "south-pole-last-degree": "the Geographic South Pole",
    "torres-del-paine-w": "the Base of the Towers",
    "atlas-traverse": "the summit of Toubkal",
    "routeburn-track": "the Divide",
}
# A trail whose first and last milestone are the same place is a loop. The Inca Road starts and
# ends on the same square in Cusco under two spellings, so it is named here.
LOOP_IDS = {"inca-road"}

# The five trails the steps hub answers in full. Search volume was not measured: these are the
# trails the audit's keyword map and the home page name.
HUB_FAQ_IDS = ["camino", "appalachian", "inca-trail", "pacific-crest", "tour-du-mont-blanc"]


def the_name(t):
    if t["id"] in THE_NAME:
        return THE_NAME[t["id"]]
    a = with_article(t["name"])
    return "the " + a[4:] if a.startswith("The ") else a


def cap(s):
    return s[:1].upper() + s[1:]


BRAND_SUFFIX = " | Watch Walks"


def title_for(t):
    """Every other page's title ends with the brand, and so do these. A title is held to 60
    characters, so "from home" (it is in the h1 and the description) made way for the brand, and the
    two longest names drop the word "walk" as well."""
    name = TITLE_NAME.get(t['id'], t['name'])
    for title in (f"Virtual {name} walk: {t['km']:,} km", f"Virtual {name}: {t['km']:,} km"):
        if len(title + BRAND_SUFFIX) <= 60:
            return title + BRAND_SUFFIX
    raise SystemExit(f"{t['id']}: no title fits 60 characters with the brand")


def h1_for(t):
    return H1_OVERRIDE.get(t["id"]) or f"Walk {t['the']} from home"


def campaign_tag(slug):
    return "trail_" + slug[:20]


# ── the catalogue: every number on every page starts here ────────────────────────────────────────
def catalogue():
    """The 41 trails with everything a page prints, each figure computed from the trail data.

    pricing.json decides WHICH trails exist and which is free. trails/<id>.json gives the length
    (its last milestone) and the landmarks. The app registry gives the display name, the region and
    the destination. The three are checked against each other and the build stops if they disagree,
    because a page built from two sources that differ is wrong on one of them.
    """
    pricing = json.load(open(PRICING, encoding="utf-8"))
    paid, free = set(pricing["trails"]), set(pricing["free"])
    keys, bl = tile_keys(), blurbs()
    ts = trails()
    ids = {t["id"] for t in ts}
    if ids != paid | free or paid & free:
        raise SystemExit("pricing.json and the app registry list different trails: "
                         f"{sorted(ids ^ (paid | free))}")
    seen = {}
    for t in ts:
        if t["free"] != (t["id"] in free):
            raise SystemExit(f"{t['id']}: the app registry and pricing.json disagree on free")
        t["slug"] = slugify(t["name"])
        if t["slug"] in seen:
            raise SystemExit(f"slug collision: {t['slug']} ({t['id']} and {seen[t['slug']]})")
        seen[t["slug"]] = t["id"]
        t["blurb"] = scrub(bl.get(t["id"], ""))
        t["pack"] = keys.get(t["id"], "")
        ms = milestones(t["id"], t["pack"])
        if len(ms) < 2 or ms[0]["km"] != 0:
            raise SystemExit(f"{t['id']}: the trail data has no trailhead at 0 km")
        if ms[-1]["km"] != t["km"]:
            raise SystemExit(f"{t['id']}: last milestone is at {ms[-1]['km']} km, registry says {t['km']}")
        t["ms"] = ms
        t["n"] = len(ms)                       # landmarks, the trailhead included
        t["places"] = len(ms) - 1              # places a walker reaches
        t["loop"] = t["id"] in LOOP_IDS or ms[0]["name"] == ms[-1]["name"]
        t["start"] = START_PROSE.get(t["id"], ms[0]["name"])
        t["end"] = END_PROSE.get(t["id"], t["destination"].split(" (")[0])
        t["the"] = the_name(t)
        t["days"], t["days_slow"] = days(t["km"]), days(t["km"], PACE_SLOW)
        t["steps"] = steps_for(t["km"])
        t["tag"] = campaign_tag(t["slug"])
        t["has_story"] = all(m["story"] for m in ms)
    tags = [t["tag"] for t in ts]
    if len(set(tags)) != len(tags) or any(len(x) > 26 for x in tags):
        raise SystemExit("campaign tags must be unique and 26 characters or fewer")
    return ts


def related(t, ts):
    """Three other trails: the same continent first, then the nearest in length."""
    others = [r for r in ts if r["id"] != t["id"]]
    others.sort(key=lambda r: (r["continent"] != t["continent"], abs(r["km"] - t["km"]), r["name"]))
    return others[:3]


# ── photographs ──────────────────────────────────────────────────────────────────────────────────
WEBP_W = 800
WEBP_MAX = 120_000
OG_W, OG_H = 1200, 630


def _stale(dest, src):
    return not os.path.exists(dest) or os.path.getmtime(dest) < os.path.getmtime(src)


def make_webp(src, dest):
    """The photograph at 800 px wide as WebP, 120 KB or less. A resize and a change of file format:
    nothing is drawn on it and it is not cropped."""
    from PIL import Image, ImageOps
    import io
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        # 800 px wide at most, and 1,000 px tall at most so a portrait shot is not three screens
        # of pixels. A few photographs are all fine detail (scree, forest canopy) and will not fit
        # in 120 KB at that size, so those step down in size and quality until they do.
        base = min(1.0, WEBP_W / im.width, 1000 / im.height)
        for scale, q in [(1, 46), (1, 40), (0.8, 46), (0.8, 36), (0.65, 40), (0.65, 28), (0.5, 30)]:
            f = base * scale
            small = im if f >= 1 else im.resize((round(im.width * f), round(im.height * f)), Image.LANCZOS)
            buf = io.BytesIO()
            small.save(buf, "WEBP", quality=q, method=6)
            if buf.tell() <= WEBP_MAX:
                break
        else:
            raise SystemExit(f"could not get {src} under {WEBP_MAX} bytes")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, "wb").write(buf.getvalue())


def make_og(src, dest):
    """The share image: the photograph cut to 1200 by 630 from its centre. Nothing is drawn on it."""
    from PIL import Image, ImageOps
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im = ImageOps.fit(im, (OG_W, OG_H), Image.LANCZOS, centering=(0.5, 0.5))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        im.save(dest, "JPEG", quality=80, optimize=True, progressive=True)


def prepare_images(t, dry, no_photos):
    """Copy each source JPEG, write its WebP, and write the trail's share image."""
    made = 0
    for m in t["ms"]:
        p = m["photo"]
        if not p:
            continue
        p["pack"] = p["dir"]
        stem = os.path.splitext(p["file"])[0]
        jpg = os.path.join(PHOTODIR, p["pack"], p["file"])
        webp = os.path.join(PHOTODIR, p["pack"], stem + ".webp")
        p["webp"] = stem + ".webp"
        if not (dry or no_photos):
            os.makedirs(os.path.dirname(jpg), exist_ok=True)
            if not (os.path.exists(jpg) and os.path.getsize(jpg) == os.path.getsize(p["src"])):
                shutil.copy2(p["src"], jpg)          # the source, kept unmodified
            if _stale(webp, p["src"]):
                make_webp(p["src"], webp)
                made += 1
        if os.path.exists(webp):
            p["w"], p["h"] = image_size(webp)
            p["bytes"] = os.path.getsize(webp)
        else:
            m["photo"] = None                         # no file, so no <img>
    first = next((m for m in t["ms"] if m["photo"]), None)
    og = os.path.join(WEB, "img", "og", t["slug"] + ".jpg")
    src = first["photo"]["src"] if first else os.path.join(WEB, "img", "trailmaps", t["id"] + ".webp")
    if not (dry or no_photos) and os.path.exists(src) and _stale(og, src):
        make_og(src, og)
    t["og"] = f"{SITE}/img/og/{t['slug']}.jpg" if os.path.exists(og) else f"{SITE}/img/home/og-machu-picchu.jpg"
    t["og_alt"] = (f"{first['name']} on {t['the']}" if first
                   else f"Satellite route map of {t['the']}")
    return made


# ── the sentences this file writes (the wording is section C4 of marketing/AUDIT_2026-12.md) ─────
def first_line(t):
    d = span_bare(t["days"])
    if t["loop"]:
        return f"{t['km']:,} km, starting and ending at {t['start']}. About {d} with the steps you already take."
    return f"{t['km']:,} km from {t['start']} to {t['end']}. About {d} with the steps you already take."


def meta_description(t):
    d = span_bare(t["days"])
    tail = f"{t['n']} landmarks, each with a story." if t["has_story"] else f"{t['n']} landmarks along the way."
    full = (f"Walk all {t['km']:,} km of {t['the']} from home with your everyday steps. "
            f"About {d} at 5,000 steps a day. {tail}")
    if len(full) <= 155:
        return full
    return f"Walk all {t['km']:,} km of {t['the']} from home. About {d} at 5,000 steps a day. {tail}"


def questions(t):
    """The three questions, used for the visible text AND the FAQPage data so they cannot differ."""
    the = t["the"]
    if t["loop"]:
        a1 = f"{t['km']:,} km, a loop that starts and ends at {t['start']}."
    else:
        a1 = f"{t['km']:,} km, from {t['start']} to {t['end']}."
    return [
        (f"How long is {the}?", a1),
        (f"How many steps is {the}?", f"About {t['steps']:,} steps at an average stride."),
        ("How long would it take with everyday steps?",
         f"About {span_with_days(t['days'])} at 5,000 steps a day, or "
         f"{span_with_days(t['days_slow'])} at 3,000."),
    ]


def arrive_words(t):
    """(the fallback sentence, the words before the date) for the arrival field."""
    where = f"you are back at {t['start']}" if t["loop"] else f"you reach {t['end']}"
    return f"At 5,000 steps a day {where} in {span(t['days'])}.", where


def under_badges(t):
    if t["free"]:
        return "The whole Inca Trail is free in the app."
    return (f"{cap(t['the'])} is bought once in the app, with no subscription. "
            "The Inca Trail is free, so you can arrive somewhere first.")


def closing_copy(t):
    """The paragraph under the second install block. appstore/test_no_stale_claims.py checks that
    this sentence is written here and is on every trail page."""
    price = "This trail is free." if t["free"] else "This trail is bought once, with no subscription."
    return (f"Your phone already counts these steps. There's no route "
            f"recording and no account needed. {price}")


def check_copy(label, text, strict, problems):
    hard, soft, _ = slopcheck.check(text)
    if hard:
        problems.append((label, hard))
        print(f"  !! slopcheck HARD FAIL {label}: {hard}")
        if strict:
            raise SystemExit("aborting on --strict")
    return hard, soft


# ── shared page parts ────────────────────────────────────────────────────────────────────────────
IOS_URL = "https://apps.apple.com/app/apple-store/id6787276123?pt=129119775&amp;ct={tag}&amp;mt=8"
PLAY_URL = ("https://play.google.com/store/apps/details?id=com.watchwalks.companion&amp;referrer="
            "utm_source%3Dwatchwalks.com%26utm_medium%3Dwebsite%26utm_campaign%3D{tag}")
NOTE = ('Works with your phone alone. A watch is optional. '
        '<a href="{P}get.html">Apple Watch, Wear OS and Garmin</a>')
LEAD = "Walk this trail with your everyday steps."


def install_block(P, tag, lead="", extra=""):
    """The install block, copied from INSTALL_BLOCK.md. One badge set a page."""
    out = ['    <div class="install">\n']
    if lead:
        out.append(f'      <p class="install-lead">{html.escape(lead)}</p>\n')
    out.append(
        '      <div class="badges">\n'
        f'        <a class="badge badge-ios" data-store="ios" href="{IOS_URL.format(tag=tag)}">'
        f'<img src="{P}img/badges/app-store.svg" alt="Download on the App Store" width="144" height="48"></a>\n'
        f'        <a class="badge badge-android" data-store="android" href="{PLAY_URL.format(tag=tag)}">'
        f'<img src="{P}img/badges/google-play.png" alt="Get it on Google Play" width="186" height="72"></a>\n'
        f'        <p class="install-qr"><img src="{P}img/badges/qr-get.svg" alt="" width="76" height="76"> '
        'On a computer? Point your phone camera here.</p>\n'
        '      </div>\n'
        f'      <p class="install-note">{NOTE.format(P=P)}</p>\n')
    if extra:
        out.append(f'      <p class="install-note">{html.escape(extra)}</p>\n')
    out.append('    </div>\n')
    return "".join(out)


def install_again(P, tag, lead=LEAD):
    return (
        '    <div class="install install-again">\n'
        f'      <p class="install-lead">{html.escape(lead)}</p>\n'
        f'      <a class="btn" data-store="auto" data-ct="{tag}" href="{P}get.html">Get Watch Walks</a>\n'
        f'      <p class="install-note"><a data-store="ios" href="{IOS_URL.format(tag=tag)}">App Store</a> or '
        f'<a data-store="android" href="{PLAY_URL.format(tag=tag)}">Google Play</a></p>\n'
        '    </div>\n')


def _reroot(block, P):
    """Rewrite the site chrome's own relative links for a page one directory down."""
    if not P:
        return block
    return re.sub(r'((?:href|src)=")(?!https?:|mailto:|tel:|#|\.\./|/)', '\\1' + P, block)


def site_chrome(P=""):
    """The header and footer, read from contact.html so they cannot drift, and the stylesheet
    address with the cache buster that page carries."""
    src = open(os.path.join(WEB, "contact.html"), encoding="utf-8").read()
    hdr = src[src.index("<header>"):src.index("</header>") + len("</header>")]
    ftr = src[src.index("<footer>"):src.index("</footer>") + len("</footer>")]
    css = re.search(r'href="(styles\.css\?v=\d+)"', src).group(1)
    return _reroot(hdr, P), _reroot(ftr, P), css


def header_for(hdr, tag):
    """The header button carries the page's own campaign tag, never the one it was copied with."""
    out, n = re.subn(r'(<a class="btn-nav" data-store="auto" data-ct=")[^"]*(")', r"\g<1>" + tag + r"\g<2>", hdr)
    if n != 1:
        raise SystemExit("the header's Get Watch Walks button has changed shape: check INSTALL_BLOCK.md")
    return out


def ld(obj):
    s = json.dumps(obj, ensure_ascii=False, indent=1)
    json.loads(s)   # parses, or the build stops here
    return '<script type="application/ld+json">\n' + s.replace("</", "<\\/") + '\n</script>\n'


def crumbs_ld(*pairs):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u}
                                for i, (n, u) in enumerate(pairs, 1)]}


def faq_ld(qa):
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]}


def head(P, title, desc, canon, og_image, og_alt, og_type, extra_head, css):
    e = html.escape
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(canon)}">
<meta name="theme-color" content="#1F5C3D">
<meta name="apple-itunes-app" content="app-id=6787276123">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="Watch Walks">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(canon)}">
<meta property="og:image" content="{e(og_image)}">
<meta property="og:image:width" content="{OG_W}">
<meta property="og:image:height" content="{OG_H}">
<meta property="og:image:alt" content="{e(og_alt)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="twitter:image" content="{e(og_image)}">
<link rel="icon" type="image/svg+xml" href="{P}favicon.svg">
<link rel="apple-touch-icon" href="{P}apple-touch-icon.png">
<link rel="stylesheet" href="{P}{css}">
<link rel="stylesheet" href="{P}trailpage.css?{PAGE_CSS_V}">
{extra_head}</head>
<body>
<a class="skip" href="#main">Skip to content</a>

"""


# Photo credits. The manifest text comes from the image's page and sometimes carries things a
# reader of a trail page has no use for: the photographer's email address, the camera and lens, the
# map position. Those are cut. The author's name and the licence always stay.
CAMERA_MAKERS = "Canon|Nikon|Sony|Olympus|Fujifilm|Fuji|Pentax|Leica|Panasonic|Lumix|Samsung|Kodak"
CREDIT_CUTS = [
    r"\S+@\S+\.\w+",                                       # an address written plainly
    r"\S+\s*[\[(]\s*at\s*[\])]\s*\S+\.\w+",                # an address written as name [at] host
    r"\bTaken with\b.*$",                                  # "Taken with Canon PowerShot G9 X"
    r"\b(?:" + CAMERA_MAKERS + r")\b.*$",                  # camera and lens after the name
    r"\bCamera location.*$",                               # the map position block
    r"^photo:\s*",
]
# A licence whose terms ask for a link to its text when no other licence notice is given.
LICENCE_LINK = {
    "FAL": "https://artlibre.org/licence/lal/en/",
    "GFDL 1.2": "https://www.gnu.org/licenses/old-licenses/fdl-1.2.html",
    "GFDL 1.3": "https://www.gnu.org/licenses/fdl-1.3.html",
    "GFDL": "https://www.gnu.org/licenses/fdl-1.3.html",
}


def clean_credit(credit):
    """(author and source, licence) with the address and camera details removed from the author."""
    head, sep, licence = credit.rpartition(", ")
    if not sep:
        raise SystemExit(f"photo credit with no licence: {credit!r}")
    author, dot, source = head.partition(" · ")
    for pat in CREDIT_CUTS:
        author = re.sub(pat, "", author, flags=re.I).strip()
    author = re.sub(r"\s{2,}", " ", author).rstrip(" ,;:+")
    if not author:
        raise SystemExit(f"photo credit left with no author: {credit!r}")
    return author + dot + source, licence.strip()


def credit_html(credit):
    e = html.escape
    head, licence = clean_credit(credit)
    url = LICENCE_LINK.get(licence)
    lic = f'<a href="{url}" rel="license">{e(licence)}</a>' if url else e(licence)
    return f"{e(head)}, {lic}"


def tail(P, arrive=True):
    """store.js is loaded without defer and is the last script in the body, as INSTALL_BLOCK.md asks."""
    return ("\n\n"
            f'<script src="{P}openin.js"></script>\n'
            + (f'<script src="{P}arrive.js"></script>\n' if arrive else "")
            + f'<script src="{P}store.js"></script>\n'
            + "</body>\n</html>\n")


HOME_OG = SITE + "/img/home/og-machu-picchu.jpg"
HOME_OG_ALT = "Machu Picchu, with the words: Your everyday steps reach Machu Picchu in 12 days"


def arrive_field(t, indent="    "):
    e = html.escape
    fallback, where = arrive_words(t)
    i = indent
    return (
        f'{i}<div class="arrive">\n'
        f'{i}  <p class="arrive-answer" data-arrive-fallback>{e(fallback)}</p>\n'
        f'{i}  <div data-arrive-live hidden>\n'
        f'{i}    <label for="steps">How many steps do you walk on an ordinary day?</label>\n'
        f'{i}    <input id="steps" class="arrive-steps" data-arrive-steps type="text" inputmode="numeric" '
        'autocomplete="off" maxlength="6" value="5,000"><span class="arrive-unit">steps a day</span>\n'
        f'{i}    <p class="arrive-answer" aria-live="polite">At <span data-arrive-echo>5,000</span> steps a day '
        f'{e(where)} on <time data-arrive-date></time>.</p>\n'
        f'{i}  </div>\n'
        f'{i}</div>\n')


# ── the trail page ───────────────────────────────────────────────────────────────────────────────
PAGE_BUDGET = 1_000_000       # bytes after a full scroll, section B5
BUDGET_MARGIN = 15_000


def _fixed_weight():
    """Everything a trail page loads besides its own HTML, its map and its photographs."""
    files = ["styles.css", "trailpage.css", "openin.js", "store.js", "arrive.js", "favicon.svg",
             "img/badges/app-store.svg", "img/badges/google-play.png", "img/badges/qr-get.svg"]
    n = sum(os.path.getsize(os.path.join(WEB, f)) for f in files if os.path.exists(os.path.join(WEB, f)))
    fonts = os.path.join(WEB, "fonts")
    if os.path.isdir(fonts):
        n += sum(os.path.getsize(os.path.join(fonts, f)) for f in os.listdir(fonts))
    return n


def inline_photo_count(t, html_bytes):
    """How many photographs load as the page scrolls. The rest wait behind a closed <details>, so
    a trail with 118 photographs still weighs 1 MB or less after a full scroll."""
    mapf = os.path.join(WEB, "img", "trailmaps", t["id"] + ".webp")
    left = PAGE_BUDGET - BUDGET_MARGIN - _fixed_weight() - html_bytes
    left -= os.path.getsize(mapf) if os.path.exists(mapf) else 0
    k = 0
    for m in t["ms"]:
        if not m["photo"]:
            continue
        left -= m["photo"].get("bytes", WEBP_MAX)
        if left < 0:
            break
        k += 1
    return k


def trail_jsonld(t, url):
    return (ld(crumbs_ld(("Watch Walks", SITE + "/"), ("Trails", SITE + "/trails.html"), (t["name"], url)))
            + ld(faq_ld(questions(t))))


def render_trail(t, ts, strict, problems, inline=None):
    e = html.escape
    P = "../"
    url = f"{SITE}/trails/{t['slug']}.html"
    title, h1, desc, lead = title_for(t), h1_for(t), meta_description(t), first_line(t)
    qa = questions(t)
    for label, txt in (("lead", lead), ("meta", desc), ("badges", under_badges(t)),
                       ("closing", closing_copy(t))):
        check_copy(f"{t['id']}/{label}", txt, strict, problems)
    if len(title) > 60 or len(desc) > 155 or "Virtual" not in title:
        raise SystemExit(f"{t['id']}: title is {len(title)} characters, description {len(desc)}")

    hdr, ftr, css = site_chrome(P)
    colour = TRAIL_COLOR.get(t["id"])
    style = f' style="--tc:{colour}"' if colour else ""
    parts = [head(P, title, desc, url, t["og"], t["og_alt"], "article", trail_jsonld(t, url), css),
             header_for(hdr, t["tag"])]
    parts.append(f'\n\n<main id="main" tabindex="-1" class="wrap tp" data-arrive data-km="{t["km"]}"{style}>\n')
    parts.append(
        '  <nav class="bc" aria-label="Breadcrumb">\n'
        '    <a href="../index.html">Home</a> <span aria-hidden="true">/</span> '
        '<a href="../trails.html">Trails</a> <span aria-hidden="true">/</span> '
        f'<span aria-current="page">{e(t["name"])}</span>\n'
        '  </nav>\n\n')

    # first screen: the h1, the first line, the badges, the visitor's own date
    parts.append(
        '  <section class="tp-hero">\n'
        f'    <span class="eyebrow">{e(eyebrow(t))}</span>\n'
        f'    <h1>{e(h1)}</h1>\n'
        f'    <p class="lead">{e(lead)}</p>\n')
    parts.append(install_block(P, t["tag"], LEAD, under_badges(t)))
    parts.append(arrive_field(t))
    if t["blurb"]:
        parts.append(f'    <p class="tp-blurb">{e(t["blurb"])}</p>\n')
    mapfile = os.path.join(WEB, "img", "trailmaps", t["id"] + ".webp")
    if os.path.exists(mapfile):
        parts.append(
            f'    <img class="tp-map" src="../img/trailmaps/{t["id"]}.webp" width="680" height="430"\n'
            f'         alt="Satellite route map of {e(t["the"])}" loading="lazy" decoding="async">\n')
    parts.append('  </section>\n\n')

    # the three questions, as visible text
    parts.append(
        '  <section class="tp-qa">\n'
        f'    <h2>{e(cap(t["the"]))} in kilometres, steps and days</h2>\n'
        '    <dl class="tq">\n')
    for q, a in qa:
        parts.append(f'      <dt>{e(q)}</dt>\n      <dd>{e(a)}</dd>\n')
    parts.append(
        '    </dl>\n'
        '    <p class="tp-note">Watch Walks counts each step as 0.72 m, so 5,000 steps is 3.6 km. Days are rounded up. '
        'There is no pace to keep and no deadline. '
        '<a href="../how-many-steps.html">See every trail in steps and days</a></p>\n')
    shot = os.path.join(WEB, "img", "trailshots", t["id"] + ".webp")
    if os.path.exists(shot):
        w, h = image_size(shot)
        parts.append(
            '    <figure class="tp-shot">\n'
            f'      <img src="../img/trailshots/{t["id"]}.webp" width="{w}" height="{h}" loading="lazy" decoding="async"\n'
            f'           alt="The Watch Walks app showing progress along {e(t["the"])}">\n'
            '    </figure>\n')
    parts.append('  </section>\n\n')

    # the places
    ms = t["ms"]
    photos = sum(1 for m in ms if m["photo"])
    parts.append('  <section class="tp-lms">\n')
    parts.append(f'    <h2 id="landmarks">{t["places"]} places you arrive at</h2>\n')
    sub = (f'You start at {e(ms[0]["name"])}. The day beside each place is the day you reach it at '
           '<span data-arrive-echo>5,000</span> steps a day.')
    if photos:
        sub += (' Each photograph is by the person credited beneath it. '
                '<a href="../attribution.html">Credits in full</a>')
    parts.append(f'    <p class="sub">{sub}</p>\n')
    parts.append('    <ol class="lm-list" start="0">\n')
    shown = 0
    for m in ms:
        km = m["km"]
        kmtxt = f"{km:,.0f}" if float(km).is_integer() else f"{km:,.1f}"
        row = f' data-km="{km:g}"' if km else ""
        parts.append(f'      <li class="lm" id="{e(m["anchor"])}"{row}>\n')
        if m["photo"]:
            p = m["photo"]
            fig = (
                '<figure class="lm-shot">\n'
                f'          <img src="../img/landmarks/{p["pack"]}/{p["webp"]}" width="{p["w"]}" height="{p["h"]}" loading="lazy"\n'
                f'               decoding="async" alt="{e(m["name"])} on {e(t["the"])}">\n'
                # The credit sits with the image. A credits page alone does not meet the licence.
                f'          <figcaption>Photo: {credit_html(p["credit"])}</figcaption>\n'
                '        </figure>\n')
            if inline is None or shown < inline:
                parts.append('        ' + fig)
            else:
                parts.append(f'        <details class="lm-more"><summary>Photograph of {e(m["name"])}</summary>\n'
                             f'        {fig}        </details>\n')
            shown += 1
        parts.append('        <div class="lm-body">\n')
        bits = []
        if km:
            bits.append(f'<span data-arrive-day>Day {days(km):,}</span>')
            bits.append(e(f"{kmtxt} km"))
        if TYPE_WORD.get(m["type"]):
            bits.append(e(TYPE_WORD[m["type"]]))
        if bits:
            parts.append(f'          <p class="lm-meta">{" &middot; ".join(bits)}</p>\n')
        parts.append(f'          <h3>{e(m["name"])}</h3>\n')
        if m["story"]:
            parts.append(f'          <p class="lm-story">{e(m["story"])}</p>\n')
        parts.append('        </div>\n      </li>\n')
    parts.append('    </ol>\n  </section>\n\n')

    # second install block, then the way on
    parts.append('  <section class="tp-cta">\n')
    parts.append(install_again(P, t["tag"]))
    parts.append(f'    <p class="tp-note">{e(closing_copy(t))}</p>\n')
    parts.append('  </section>\n\n')

    parts.append('  <section class="tp-rel">\n'
                 '    <h2>Three more trails</h2>\n'
                 '    <ul class="rel-list">\n')
    for r in related(t, ts):
        parts.append(f'      <li><a href="{r["slug"]}.html">{e(r["name"])}</a> '
                     f'<span>{r["km"]:,} km &middot; {e(span(r["days"]))} at 5,000 steps a day</span></li>\n')
    parts.append('    </ul>\n'
                 f'    <p class="sub"><a href="../trails.html">See all {len(ts)} trails</a> &middot; '
                 '<a href="../how-many-steps.html">How many steps is each trail?</a> &middot; '
                 '<a href="../faq.html">Questions</a></p>\n'
                 '  </section>\n')
    parts.append('\n</main>\n\n')
    parts.append(ftr)
    parts.append(tail(P))
    return "".join(parts)


# ── the steps hub ────────────────────────────────────────────────────────────────────────────────
def hub_questions(ts):
    byid = {t["id"]: t for t in ts}
    out = []
    for tid in HUB_FAQ_IDS:
        t = byid[tid]
        out.append((f"How many steps is {t['the']}?",
                    f"About {t['steps']:,} steps at an average stride. {cap(t['the'])} is {t['km']:,} km, "
                    f"which is about {span_with_days(t['days'])} at 5,000 steps a day."))
    return out


def render_hub(ts, strict, problems):
    e = html.escape
    n = len(ts)
    url = SITE + "/how-many-steps.html"
    title = f"How many steps to walk the Camino and {n - 1} more trails"
    desc = (f"How many steps it takes to walk the Camino de Santiago, the Appalachian Trail, the Inca Trail "
            f"and {n - 3} more, and how many days at your own pace.")
    intro = "Every trail in Watch Walks, in steps and in days. Change the number to your own."
    check_copy("hub/meta", desc, strict, problems)
    if len(title) > 60 or len(desc) > 155:
        raise SystemExit(f"steps hub: title {len(title)}, description {len(desc)}")
    qa = hub_questions(ts)
    hdr, ftr, css = site_chrome("")
    extra = ld(crumbs_ld(("Watch Walks", SITE + "/"), ("How many steps is each trail?", url))) + ld(faq_ld(qa))
    parts = [head("", title, desc, url, HOME_OG, HOME_OG_ALT, "website", extra, css), header_for(hdr, "steps")]
    parts.append('\n\n<main id="main" tabindex="-1" class="wrap tp" data-arrive data-km="43">\n'
                 '  <nav class="bc" aria-label="Breadcrumb">\n'
                 '    <a href="index.html">Home</a> <span aria-hidden="true">/</span> '
                 '<span aria-current="page">How many steps is each trail?</span>\n'
                 '  </nav>\n\n'
                 '  <section class="tp-hero">\n'
                 '    <h1>How many steps is each trail?</h1>\n'
                 f'    <p class="lead">{e(intro)}</p>\n')
    parts.append(install_block("", "steps", "", "The whole Inca Trail is free in the app."))
    parts.append(
        '    <div class="arrive">\n'
        '      <p class="arrive-answer" data-arrive-fallback>The days below are at 5,000 steps a day.</p>\n'
        '      <div data-arrive-live hidden>\n'
        '        <label for="steps">How many steps do you walk on an ordinary day?</label>\n'
        '        <input id="steps" class="arrive-steps" data-arrive-steps type="text" inputmode="numeric" '
        'autocomplete="off" maxlength="6" value="5,000"><span class="arrive-unit">steps a day</span>\n'
        '        <p class="arrive-hint">The days below are at <span data-arrive-echo>5,000</span> steps a day.</p>\n'
        '      </div>\n'
        '    </div>\n'
        '  </section>\n\n'
        '  <section class="tp-qa">\n'
        f'    <h2>All {n} trails, shortest first</h2>\n'
        '    <div class="st-wrap">\n'
        '    <table class="st">\n'
        '      <caption>Length, steps and days for every Watch Walks trail</caption>\n'
        '      <thead><tr><th scope="col">Trail</th><th scope="col">Length</th>'
        '<th scope="col">Steps</th><th scope="col">Days at your pace</th></tr></thead>\n'
        '      <tbody>\n')
    for t in sorted(ts, key=lambda t: (t["km"], t["name"])):
        free = ' <span class="tag free">Free</span>' if t["free"] else ""
        parts.append(
            f'        <tr data-km="{t["km"]}"><th scope="row"><a href="trails/{t["slug"]}.html">{e(t["name"])}</a>{free}</th>'
            f'<td>{t["km"]:,} km</td><td>{t["steps"]:,}</td>'
            f'<td><span data-arrive-days>{t["days"]:,}</span> days</td></tr>\n')
    parts.append(
        '      </tbody>\n'
        '    </table>\n'
        '    </div>\n'
        '    <p class="tp-note">Watch Walks counts each step as 0.72 m, so 5,000 steps is 3.6 km. Steps and days are '
        'rounded up. There is no pace to keep and no deadline, and the trail waits where you stopped.</p>\n'
        '  </section>\n\n'
        '  <section class="tp-qa">\n'
        '    <h2>Five trails, answered in full</h2>\n'
        '    <dl class="tq">\n')
    for q, a in qa:
        parts.append(f'      <dt>{e(q)}</dt>\n      <dd>{e(a)}</dd>\n')
    parts.append(
        '    </dl>\n'
        f'    <p class="sub"><a href="trails.html">See all {n} trails with their maps</a> &middot; '
        '<a href="trails/inca-trail.html">Walk the Inca Trail from home</a> &middot; '
        '<a href="index.html">How Watch Walks works</a></p>\n'
        '  </section>\n\n'
        '  <section class="tp-cta">\n')
    parts.append(install_again("", "steps", "Start with the Inca Trail. It is free."))
    parts.append(
        '  </section>\n'
        '\n</main>\n\n')
    parts.append(ftr)
    parts.append(tail(""))
    return "".join(parts)


# ── the trails index ─────────────────────────────────────────────────────────────────────────────
CARD_RE = re.compile(r'(<article class="tcard" data-trail="([a-z0-9-]+)"[^>]*>)(.*?)<div class="tc-body">.*?</article>',
                     re.S)


def render_index(ts, strict, problems):
    """trails.html. The route maps and their pin overlays are drawn by _gen_trailmaps.py and are
    kept exactly as they are: this takes each card's map, and writes the page and the card text
    around it. Running it twice changes nothing."""
    e = html.escape
    n = len(ts)
    byid = {t["id"]: t for t in ts}
    old = open(os.path.join(WEB, "trails.html"), encoding="utf-8").read()
    a = old.index('<section class="tcont">')
    m = re.search(r'<p class="sat-credit">.*?</p>', old, flags=re.S)
    grid, credit = old[a:m.start()], m.group(0)
    seen = []

    def card(mm):
        t = byid.get(mm.group(2))
        if not t:
            raise SystemExit(f"trails.html has a card for {mm.group(2)!r}, which is not a trail")
        seen.append(t["id"])
        prof_ = re.search(r'<div class="tc-prof">.*?</span></div>', mm.group(0), flags=re.S)
        # The lead says once that every other trail is bought once. 40 identical pills said it 40 times.
        tag = '<span class="tag free">Free</span>' if t["free"] else ""
        return (
            mm.group(1) + mm.group(3)
            + f'<div class="tc-body"><div class="tc-head"><h3>{e(t["name"])}</h3>{tag}</div>'
            + f'<p class="tc-region">{e(t["region"])}</p>'
            + (f'<p class="tc-blurb">{e(t["blurb"])}</p>' if t["blurb"] else "")
            + (prof_.group(0) if prof_ else "")
            + f'<ul class="tc-stats"><li><b>{t["km"]:,}</b> km</li><li><b>{t["n"]}</b> landmarks</li>'
            + f'<li class="tc-weeks">{e(span(t["days"]))}</li></ul>'
            + f'<p class="tc-more"><a href="trails/{t["slug"]}.html">{e(h1_for(t))}</a></p>'
            + '</div></article>')

    grid = CARD_RE.sub(card, grid)
    if sorted(seen) != sorted(byid):
        raise SystemExit(f"trails.html cards and the catalogue differ: {sorted(set(byid) ^ set(seen))}")

    # The first map is the largest thing on the first screen of a phone, so it must not wait for a
    # scroll: no loading="lazy", and a high fetch priority. Every other map stays lazy.
    maps = list(re.finditer(r'<img class="tm"[^>]*>', grid))
    if not maps:
        raise SystemExit("trails.html: no route map found in the first card")
    first = re.sub(r' (?:loading="lazy"|fetchpriority="high")', "", maps[0].group(0))
    first = first.replace('<img class="tm"', '<img class="tm" fetchpriority="high"', 1)
    grid = grid[:maps[0].start()] + first + grid[maps[0].end():]

    # 41 cards are about 21,000 px on a phone. Each region heading gets an id and the hero links to it.
    regions = []

    def region(mm):
        regions.append(mm.group(1))
        return f'<section class="tcont"><h2 id="region-{slugify(mm.group(1))}">{mm.group(1)}</h2>'

    grid = re.sub(r'<section class="tcont"><h2(?: id="[^"]*")?>([^<]+)</h2>', region, grid)
    if len(regions) < 4:
        raise SystemExit(f"trails.html: only {len(regions)} region headings found")

    url = SITE + "/trails.html"
    title = f"{n} virtual trails to walk from home | Watch Walks"
    h1 = f"{n} real trails, walked from home"
    desc = (f"All {n} Watch Walks trails with their length, landmarks and the days each takes at 5,000 steps "
            f"a day. The Inca Trail is free. The rest are bought once.")
    lead = (f"Each map traces the real route, with a pin at every landmark. The time on each card is at 5,000 "
            f"steps a day. The Inca Trail is free. Each of the other {n - 1} is bought once, with no subscription.")
    for label, txt in (("index/meta", desc), ("index/lead", lead)):
        check_copy(label, txt, strict, problems)
    if len(title) > 60 or len(desc) > 155:
        raise SystemExit(f"trails.html: title {len(title)}, description {len(desc)}")
    items = {"@context": "https://schema.org", "@type": "ItemList", "numberOfItems": n,
             "itemListElement": [{"@type": "ListItem", "position": i, "name": byid[tid]["name"],
                                  "url": f"{SITE}/trails/{byid[tid]['slug']}.html"}
                                 for i, tid in enumerate(seen, 1)]}
    hdr, ftr, css = site_chrome("")
    extra = ld(crumbs_ld(("Watch Walks", SITE + "/"), ("Trails", url))) + ld(items)
    parts = [head("", title, desc, url, HOME_OG, HOME_OG_ALT, "website", extra, css), header_for(hdr, "trails")]
    parts.append('\n\n<main id="main" tabindex="-1" class="wrap">\n\n'
                 '  <section class="tp-hero tp-index">\n'
                 f'    <h1>{e(h1)}</h1>\n'
                 f'    <p class="lead">{e(lead)}</p>\n')
    parts.append(install_block("", "trails"))
    parts.append('    <nav class="tp-regions" aria-label="Jump to a region">\n      <span>Jump to</span>\n'
                 + "".join(f'      <a href="#region-{slugify(r)}">{e(r)}</a>\n' for r in regions)
                 + '    </nav>\n'
                 '    <p class="sub"><a href="how-many-steps.html">How many steps is each trail?</a></p>\n'
                 '  </section>\n\n')
    parts.append(grid.rstrip() + "\n  " + credit + "\n\n")
    parts.append('  <section class="tp-cta">\n')
    parts.append(install_again("", "trails", "Start with the Inca Trail. It is free."))
    parts.append('  </section>\n\n</main>\n\n')
    parts.append(ftr)
    parts.append(tail("", arrive=False))
    return "".join(parts)


# ── the shared stylesheet for these pages ────────────────────────────────────────────────────────
PAGE_CSS = """/* Styles for the trail pages, the trails index and the steps hub. Written by
   _gen_trailpages.py: change it there. styles.css is not touched.

   Every colour here is a styles.css token, so the dark theme works. The one exception is --tc, the
   trail's own colour, set inline on <main>. It is used as a rule and a tint and never as text. */

.tp { padding-bottom: 24px; }

.bc { font-size: 13px; color: var(--subtle); padding: 20px 0 0; }
.bc a { color: var(--subtle); text-decoration: underline; text-underline-offset: 2px; }
.bc a:hover { color: var(--text); }
.bc span[aria-hidden] { padding: 0 4px; }

.tp-hero { border-top: none; padding: 22px 0 34px; }
.tp-hero h1 {
  font-size: clamp(30px, 4.6vw, 46px); font-weight: 800; letter-spacing: -0.02em;
  line-height: 1.08; margin-top: 10px;
}
.tp-hero .lead { max-width: 40em; margin-top: 14px; }
.tp-hero .arrive { max-width: 40em; }
.tp-index { padding-top: 48px; }
.tp-blurb { font-size: 18px; color: var(--text); margin-top: 26px; max-width: 40em; }
.tp-map {
  display: block; width: 100%; max-width: 680px; height: auto; margin-top: 22px;
  border-radius: var(--r-panel); border: 1px solid var(--line);
  border-left: 4px solid var(--tc, var(--accent));
}

/* On a wide screen the route map sits beside the opening text. It used to wait under it, which
   left the right half of the first screen empty. Without :has() the page is one column, as before. */
@media (min-width: 1040px) {
  .tp-hero:has(> .tp-map) { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 470px); column-gap: 44px; }
  .tp-hero:has(> .tp-map) > * { grid-column: 1; }
  .tp-hero:has(> .tp-map) > .tp-map { grid-column: 2; grid-row: 1 / span 5; align-self: start; margin-top: 12px; }
}

.tp-qa, .tp-lms, .tp-cta, .tp-rel { border-top: 1px solid var(--line); padding: 44px 0 34px; }
.tp-qa h2, .tp-lms h2, .tp-rel h2 { font-size: clamp(22px, 3vw, 30px); letter-spacing: -0.01em; margin-top: 0; }
.tp-qa .sub, .tp-lms .sub, .tp-rel .sub, .tp-hero .sub {
  color: var(--subtle); font-size: 15px; margin: 14px 0 0; max-width: 44em;
}
.tp .sub a, .tp-note a, .tp-hero .sub a { color: var(--text); text-decoration: underline; text-underline-offset: 2px; }
.tq { margin: 22px 0 0; max-width: 44em; }
.tq dt { font-family: var(--font-display); font-weight: 600; font-size: 19px; margin-top: 18px; }
.tq dd { margin: 4px 0 0; font-size: 17px; line-height: 1.55; color: var(--text); }
.tp-note { margin-top: 20px; font-size: 15px; line-height: 1.55; color: var(--subtle); max-width: 44em; }
.tp-shot { margin: 26px 0 0; max-width: 520px; }
.tp-shot img { display: block; width: 100%; height: auto; border-radius: var(--r-card); border: 1px solid var(--line); }

.lm-list { list-style: none; margin: 30px 0 0; padding: 0; display: grid; gap: 26px; }
/* The site header is sticky, so a link to #roncesvalles must not land under it. */
.lm, .tp-lms h2 { scroll-margin-top: 84px; }
.lm {
  display: grid; grid-template-columns: 300px 1fr; gap: 22px; align-items: start;
  padding-bottom: 26px; border-bottom: 1px solid var(--line);
}
.lm:last-child { border-bottom: none; }
.lm > .lm-body:first-child { grid-column: 1 / -1; }
.lm-shot { margin: 0; }
/* The photograph keeps its own shape. It is never cropped to a fixed box. */
.lm-shot img {
  display: block; width: 100%; height: auto; max-height: 400px; object-fit: contain;
  border-radius: var(--r-card); border: 1px solid var(--line); background: var(--bg3);
}
.lm-shot figcaption { margin-top: 7px; font-size: 12px; line-height: 1.45; color: var(--subtle); }
/* A photograph that waits to be asked for. The native triangle read as an unstyled page, so the
   summary is drawn as the button it is, with a mark that turns when it opens. */
.lm-more summary {
  list-style: none; cursor: pointer; display: inline-flex; align-items: center; gap: 9px;
  min-height: 44px; padding: 0 16px; font-size: 14px; font-weight: 700; color: var(--text);
  border: 1px solid var(--line-strong); border-radius: var(--r-card); background: var(--bg2);
}
.lm-more summary::-webkit-details-marker { display: none; }
.lm-more summary::before {
  content: ""; width: 7px; height: 7px; flex: none; margin-top: -3px;
  border-right: 2px solid currentColor; border-bottom: 2px solid currentColor; transform: rotate(45deg);
}
.lm-more[open] summary::before { margin-top: 3px; transform: rotate(225deg); }
.lm-more summary:hover { background: var(--bg3); }
.lm-more[open] summary { margin-bottom: 12px; }
.lm-meta { font-size: 13px; font-weight: 700; color: var(--subtle); }
.lm-meta [data-arrive-day] { color: var(--text); }
.lm-body h3 { font-size: 21px; margin-top: 5px; }
.lm-story { margin-top: 9px; font-size: 16px; line-height: 1.65; color: var(--text); max-width: 44em; }

.tp-cta .install { margin-top: 0; }
.rel-list { list-style: none; margin: 22px 0 0; padding: 0; display: grid; gap: 8px; grid-template-columns: repeat(3, 1fr); }
.rel-list li { padding: 11px 14px; border: 1px solid var(--line); border-radius: var(--r-card); background: var(--bg2); }
.rel-list a { font-weight: 700; }
.rel-list span { display: block; font-size: 13px; color: var(--subtle); margin-top: 2px; }

/* the steps hub table */
.st-wrap { overflow-x: auto; margin-top: 22px; }
.st { width: 100%; max-width: 760px; border-collapse: collapse; font-size: 16px; font-variant-numeric: tabular-nums; }
.st caption { text-align: left; font-size: 14px; color: var(--subtle); padding-bottom: 10px; }
.st th, .st td { padding: 11px 12px 11px 0; border-bottom: 1px solid var(--line); text-align: right; white-space: nowrap; }
.st th:first-child { text-align: left; white-space: normal; font-weight: 600; }
.st thead th { font-size: 13px; font-weight: 700; color: var(--subtle); border-bottom: 1px solid var(--line-strong); }
.st tbody th a { text-decoration: underline; text-underline-offset: 2px; }
.st .tag { margin-left: 6px; }

/* the trails index */
.tp-regions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 22px; }
.tp-regions span { font-size: 14px; font-weight: 700; color: var(--subtle); margin-right: 2px; }
.tp-regions a {
  display: inline-flex; align-items: center; min-height: 44px; padding: 0 14px; font-size: 15px; font-weight: 600;
  color: var(--text); border: 1px solid var(--line-strong); border-radius: var(--r-card); background: var(--bg2);
}
.tp-regions a:hover { background: var(--bg3); }
/* The site header is sticky, so a region link must not land under it. */
.tcont h2 { scroll-margin-top: 84px; }
.tc-more { margin: 10px 0 0; font-size: 14px; font-weight: 700; }
.tc-more a { text-decoration: underline; text-underline-offset: 2px; }

@media (max-width: 860px) {
  .lm { grid-template-columns: 1fr; gap: 14px; }
  .lm-shot { max-width: 420px; }
  .rel-list { grid-template-columns: 1fr; }
}
/* On a phone the steps table was wider than the screen and its last column, the days at the
   visitor's own pace, was the one cut off. The step count goes, because it is the days restated,
   and each trail page carries it. */
@media (max-width: 560px) {
  .st { font-size: 15px; }
  .st th:nth-child(3), .st td:nth-child(3) { display: none; }
  .st th, .st td { padding-right: 0; padding-left: 12px; }
  .st th:first-child { padding-left: 0; }
}
"""


# ── sitemap / robots ─────────────────────────────────────────────────────────────────────────────
# The pages section B5 names for the sitemap, in its order.
SITEMAP_CORE = [("", "1.0"), ("trails.html", "0.9"), ("how-many-steps.html", "0.8"),
                ("virtual-walking-challenges.html", "0.8"), ("get.html", "0.8"), ("faq.html", "0.6"),
                ("compatibility.html", "0.6"), ("setup-apple.html", "0.5"), ("setup-garmin.html", "0.5"),
                ("setup-wearos.html", "0.5"),
                # Owner ruling O12, 19 December 2026: the legal pages are listed again. privacy.html
                # is the address both store listings give, and delete-account.html is Play's.
                ("privacy.html", "0.3"), ("terms.html", "0.3"), ("delete-account.html", "0.3"),
                ("contact.html", "0.3"), ("attribution.html", "0.2")]


def is_noindex(path):
    """True for a page a search engine should not list: one marked noindex, one that refreshes to
    another page, or one whose canonical link names a different page (the old join pages)."""
    txt = open(path, encoding="utf-8").read()
    if re.search(r'<meta\s+name="robots"\s+content="[^"]*noindex', txt, flags=re.I):
        return True
    if re.search(r'<meta\s+http-equiv="refresh"', txt, flags=re.I):
        return True
    canon = re.search(r'<link rel="canonical" href="([^"]+)"', txt)
    name = os.path.relpath(path, WEB).replace(os.sep, "/")
    own = {SITE + "/" + name} | ({SITE + "/"} if name == "index.html" else set())
    return bool(canon and canon.group(1) not in own)


def sitemap_pages(ts):
    """Exactly the list section B5 names, the five legal pages and the trail pages: 56 addresses.
    Nothing else gets in.
    A new page is added to SITEMAP_CORE by hand, so a page nobody chose to list never appears."""
    pages = []
    for f, pri in SITEMAP_CORE:
        p = os.path.join(WEB, f or "index.html")
        if not os.path.exists(p):
            raise SystemExit(f"sitemap: {f or 'index.html'} does not exist")
        if is_noindex(p):
            raise SystemExit(f"sitemap: {f} is marked noindex")
        pages.append((f"{SITE}/{f}", pri))
    for t in ts:
        pages.append((f"{SITE}/trails/{t['slug']}.html", "0.9"))
    return pages


def write_sitemap(pages, dry):
    body = ['<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, pri in pages:
        body.append(f'  <url><loc>{loc}</loc><priority>{pri}</priority></url>')
    body.append('</urlset>')
    txt = "\n".join(body) + "\n"
    print(f"sitemap.xml: {len(pages)} urls")
    if not dry:
        open(os.path.join(WEB, "sitemap.xml"), "w", encoding="utf-8").write(txt)


def fix_robots(dry):
    """Extend, never replace: the file carries a Disallow for /download/, which must stay. The
    account of why that folder was deleted is in this file's history (the robots.txt before 19
    December 2026), not on the public site. Only make sure the Sitemap line is there."""
    p = os.path.join(WEB, "robots.txt")
    txt = open(p, encoding="utf-8").read()
    want = f"Sitemap: {SITE}/sitemap.xml"
    if want in txt:
        print("robots.txt: already names the sitemap, left alone")
        return
    txt = txt.rstrip() + "\n" + want + "\n"
    if not dry:
        open(p, "w", encoding="utf-8").write(txt)
    print("robots.txt: sitemap line added")


# The only top level pages this generator may write. Every other page belongs to package 1 or is
# off limits, and write_page() refuses it.
OWNED_TOP_LEVEL = {"trails.html", "how-many-steps.html", "sitemap.xml", "trailpage.css"}


def write_page(path, text, dry):
    rel = os.path.relpath(path, WEB).replace(os.sep, "/")
    if not (rel in OWNED_TOP_LEVEL or re.fullmatch(r"trails/[a-z0-9-]+\.html", rel)):
        raise SystemExit(f"refusing to write {rel}: this generator does not own it")
    if not dry:
        open(path, "w", encoding="utf-8").write(text)


def report_missing_canonicals():
    """Pages with no canonical link are REPORTED and never edited. This used to write the tag into
    any page that lacked one, which reached into pages another package owns."""
    missing = []
    for f in sorted(os.listdir(WEB)):
        if f.endswith(".html") and 'rel="canonical"' not in open(os.path.join(WEB, f), encoding="utf-8").read():
            missing.append(f)
    print(f"pages with no canonical link (reported, not edited): {', '.join(missing) or 'none'}")
    return missing


# ── build ────────────────────────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true", help="write nothing")
    ap.add_argument("--no-photos", action="store_true", help="write no image files")
    ap.add_argument("--strict", action="store_true", help="abort on any slopcheck hard fail")
    ap.add_argument("--only", default="", help="build one trail id, for a quick look")
    a = ap.parse_args()

    ts = catalogue()
    problems, made = [], 0
    if not a.dry:
        os.makedirs(OUTDIR, exist_ok=True)
        write_page(os.path.join(WEB, "trailpage.css"), PAGE_CSS, a.dry)

    for t in ts:
        made += prepare_images(t, a.dry, a.no_photos)
    for t in ts:
        if a.only and t["id"] != a.only:
            continue
        page = render_trail(t, ts, a.strict, problems)
        k = inline_photo_count(t, len(page.encode("utf-8")))
        photos = sum(1 for m in t["ms"] if m["photo"])
        if k < photos:
            page = render_trail(t, ts, False, [], inline=k)
        write_page(os.path.join(OUTDIR, t["slug"] + ".html"), page, a.dry)
        print(f"  {t['slug']:32s} {t['km']:>5,} km  {t['steps']:>9,} steps  {t['days']:>5,} days  "
              f"{t['n']:3d} landmarks  {photos:3d} photos ({min(k, photos)} inline)")
    print(f"\n{len(ts)} trails, {made} WebP photographs written")
    if a.only:
        return

    write_page(os.path.join(WEB, "how-many-steps.html"), render_hub(ts, a.strict, problems), a.dry)
    write_page(os.path.join(WEB, "trails.html"), render_index(ts, a.strict, problems), a.dry)
    report_missing_canonicals()
    write_sitemap(sitemap_pages(ts), a.dry)
    fix_robots(a.dry)

    if problems:
        print(f"\n!! {len(problems)} generated passages failed slopcheck:")
        for lbl, hard in problems:
            print(f"   {lbl}: {hard}")
    else:
        print("\nslopcheck: every generated passage passed the hard checks")


if __name__ == "__main__":
    main()
