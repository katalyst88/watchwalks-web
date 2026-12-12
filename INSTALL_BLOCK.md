# The install block, the days rule and the campaign tags

Shared by every page on watchwalks.com. Package 1 owns these files. Other packages read them and
copy the markup below exactly.

| File | What it is |
|---|---|
| `store.js` | Store addresses, platform detection, the social source suffix |
| `arrive.js` | The days rule and the arrival date field |
| `img/badges/app-store.svg` | Apple's "Download on the App Store" badge, black, 119.66 by 40 |
| `img/badges/google-play.png` | Google's "Get it on Google Play" badge, 646 by 250 with its own clear space |
| `img/badges/qr-get.svg` | QR code for `https://watchwalks.com/get.html?go=1` |
| `styles.css` | `.install`, `.badges`, `.badge`, `.install-note`, `.install-qr`, `.install-legal`, `.arrive` |
| `test_store.js` | `node test_store.js` checks the tag mapping, the 30 character limit and the days rule |

## 1. The install block

`{P}` is the path back to the site root: empty on a top level page, `../` on a page in `trails/`.
`{TAG}` is the page's campaign tag (section 3). Write the addresses in full in the HTML, so the
block works with JavaScript off.

```html
<div class="install">
  <p class="install-lead">Walk this trail with your everyday steps.</p>
  <div class="badges">
    <a class="badge badge-ios" data-store="ios" href="https://apps.apple.com/app/apple-store/id6787276123?pt=129119775&amp;ct={TAG}&amp;mt=8"><img src="{P}img/badges/app-store.svg" alt="Download on the App Store" width="144" height="48"></a>
    <a class="badge badge-android" data-store="android" href="https://play.google.com/store/apps/details?id=com.watchwalks.companion&amp;referrer=utm_source%3Dwatchwalks.com%26utm_medium%3Dwebsite%26utm_campaign%3D{TAG}"><img src="{P}img/badges/google-play.png" alt="Get it on Google Play" width="186" height="72"></a>
    <p class="install-qr"><img src="{P}img/badges/qr-get.svg" alt="" width="76" height="76"> On a computer? Point your phone camera here.</p>
  </div>
  <p class="install-note">Works with your phone alone. A watch is optional. <a href="{P}get.html">Apple Watch, Wear OS and Garmin</a></p>
</div>
```

Rules:

- The `install-lead` line is optional. Leave the `<p>` out where the heading above already says it.
- The `install-qr` paragraph is optional. Use it once a page at most. CSS shows it only on a wide
  screen that is not a phone.
- The `install-note` wording is fixed: `Works with your phone alone. A watch is optional.` A page
  may add its own sentence after it in a second `<p class="install-note">`, such as
  `The whole Inca Trail is free in the app.`
- Keep `data-store="ios"` and `data-store="android"` on the two links. `store.js` finds them by it.
- Keep `width` and `height` on the images. They stop the page jumping while it loads.
- No `target="_blank"`. On a phone the store opens in its own app either way.
- Load the script once, as the last thing in the body and without `defer`:
  `<script src="{P}store.js"></script>`. Every page on the site does it this way.

**A second block on the same page** (after the landmark list on a trail page). Apple's guidelines
ask for one App Store badge per layout, so the second block is the one button with two text links:

```html
<div class="install install-again">
  <p class="install-lead">Walk this trail with your everyday steps.</p>
  <a class="btn" data-store="auto" data-ct="{TAG}" href="{P}get.html">Get Watch Walks</a>
  <p class="install-note"><a data-store="ios" href="https://apps.apple.com/app/apple-store/id6787276123?pt=129119775&amp;ct={TAG}&amp;mt=8">App Store</a> or <a data-store="android" href="https://play.google.com/store/apps/details?id=com.watchwalks.companion&amp;referrer=utm_source%3Dwatchwalks.com%26utm_medium%3Dwebsite%26utm_campaign%3D{TAG}">Google Play</a></p>
</div>
```

`a[data-store="auto"]` goes to `get.html` with JavaScript off and on a desktop. On an iPhone or an
Android phone `store.js` points it at that phone's store with the tag in `data-ct`.

**The compact form**, for support and legal pages: add `install-compact` to the outer class and use
the lead `Get Watch Walks. The whole Inca Trail is free.`

**The credit line.** Apple asks for a trademark credit once on any page that shows its badge. The
shared footer carries it, in `<p class="foot-legal">` inside `.foot-note`:

```html
<div class="foot-note">&copy; 2026 Watch Walks
  <p class="foot-legal">Apple, the Apple logo, iPhone and Apple Watch are trademarks of Apple Inc., registered in the U.S. and other countries. App Store is a service mark of Apple Inc. Google Play and the Google Play logo are trademarks of Google LLC. Garmin and Connect IQ are trademarks of Garmin Ltd. or its subsidiaries.</p>
</div>
```

A page with its own compact footer (`trails.html`) adds the same paragraph. The `foot-blurb`
sentence is not changed by this.

### Where the badges came from, and the rules followed

| Badge | Source, downloaded 11 December 2026 | Guidelines |
|---|---|---|
| App Store | `https://tools.applemediaservices.com/api/badges/download-on-the-app-store/black/en-us?size=250x83` | `https://developer.apple.com/app-store/marketing/guidelines/` |
| Google Play | `https://play.google.com/intl/en_us/badges/static/images/badges/en_badge_web_generic.png` | `https://partnermarketinghub.withgoogle.com/brands/google-play/google-play/lockups-icons-badges/` |

Apple, read 12 December 2026: the black badge is preferred and is the one to use beside another
store's badge. Minimum height on screen is 40 px (ours is 48). Clear space is a quarter of the
badge height (12 px, ours is 14). The artwork is not modified, angled or animated, and the grey
border is part of it. One App Store badge per layout. Credit Apple once per site page, where the
legal notices are.

Google, read 12 December 2026: clear space is a quarter of the badge height (the file carries it).
Minimum height is 28 px. Beside other store badges the Google Play badge is the same size or
larger (both are 48 px tall, and the Google one is wider). The colour, the elements and the scale
are not changed.

Garmin has no badge here. The Connect IQ link is a text link.

## 2. The days rule

One pace is used everywhere: 5,000 steps a day at a 0.72 m stride, which is 3.6 km a day.

- `days = trail km / 3.6`, rounded up. A 45 km trail is 12.5 days of walking, so the copy says 13.
- For the slow line, 3,000 steps a day is 2.16 km: `days_slow = trail km / 2.16`, rounded up.
- For any step count: `days = km / (steps x 0.00072)`, rounded up.
- An arrival date is today plus that number of days. A walker who starts in the morning arrives a
  day early, which is the safe direction for a promise.
- Steps for a trail: `ceil(km x 1000 / 0.72)`, rounded UP so the count is never a step short.
  43 km is 59,723 steps. `WWArrive.steps(43)` gives the same, and in Python it is
  `-(-round(km * 100000) // 72)`.
- Places a walker reaches: the milestone count less the trailhead at 0 km. The Inca Trail has 12
  milestones, so 11 places.

Do the division in whole numbers, or a trail that divides exactly comes out a day long (36 / 3.6 is
10.000000000000002 in floating point). In Python:

```python
def days(km, steps=5000):
    return -(-round(km * 100000) // (steps * 72))   # ceil, in centimetres
```

`arrive.js` does the same: `WWArrive.days(43, 5000)` is 12, `WWArrive.days(43, 3000)` is 20,
`WWArrive.days(36, 5000)` is 10.

A static page prints the 5,000 step answer in its HTML. `arrive.js` then replaces it with the
visitor's own number and date when they type one.

### The arrival field

```html
<div class="arrive" data-arrive data-km="43">
  <p data-arrive-fallback>At 5,000 steps a day you reach Machu Picchu in 12 days.</p>
  <div data-arrive-live hidden>
    <label for="steps">How many steps do you walk on an ordinary day?</label>
    <input id="steps" class="arrive-steps" data-arrive-steps type="text" inputmode="numeric" autocomplete="off" maxlength="6" value="5,000">
    <p class="arrive-error" data-arrive-error aria-live="polite"></p>
    <p class="arrive-answer" aria-live="polite">At <span data-arrive-echo>5,000</span> steps a day you reach Machu Picchu on <time data-arrive-date></time>.</p>
  </div>
</div>
<script src="{P}arrive.js"></script>
```

What `arrive.js` fills, inside one `[data-arrive]` block:

| Attribute | Filled with |
|---|---|
| `data-arrive-echo` | the step count, `5,000` |
| `data-arrive-days` | whole days, `12` |
| `data-arrive-span` | `12 days`, `about 7 months`, `about 2 years 8 months` |
| `data-arrive-date` | `Wednesday 23 December`, with day and month names in the page language (`lang` on `<html>`). On a `<time>` the `datetime` is set too |
| `data-arrive-day` | `Day 5`, for a landmark at that distance. The attribute takes no value: the number comes from the days rule and the element's own `data-km` |
| `data-arrive-error` | empty, or `Enter a number from 500 to 60,000.` while the entry is not a count in that range. Give it `aria-live="polite"`. If the block has none, the script adds one after the field |

Each filled element takes its distance from the nearest ancestor that has `data-km`. So a table
puts `data-km` on each `<tr>` and one field drives every row, which is how the steps hub works:

```html
<div data-arrive data-km="43">
  <div data-arrive-live hidden><input data-arrive-steps value="5,000" ...></div>
  <table>
    <tr data-km="780"><th>Camino de Santiago</th><td>780 km</td><td>1,083,334</td><td data-arrive-days>217</td></tr>
  </table>
</div>
```

Print the 5,000 step answer inside each filled element in the HTML. It is what a visitor with
JavaScript off reads, and what a search engine reads.

`[data-arrive-fallback]` is hidden and `[data-arrive-live]` is shown when the script runs. A count
under 500 or over 60,000 leaves the last good answer on screen and sets `aria-invalid` on the field.
The script stores nothing and sends nothing.

## 3. Campaign tags

Every App Store and Google Play link carries a tag, so the two store consoles can count taps by
page. No other measuring is done.

| Tag | Where |
|---|---|
| `home_hero` | Home, first screen |
| `home_arrive` | Home, the closing block with the visitor's date |
| `home_nav` | Home, the header button. On a phone it opens that phone's store |
| `nav` | The header button on every other page |
| `home_sticky` | Home, the bar that follows a phone visitor down the page |
| `get` | `get.html`, and the QR code |
| `challenges` | `virtual-walking-challenges.html` |
| `faq` | `faq.html` |
| `setup` | `setup-*.html`, `compatibility.html` |
| `other` | Every other top level page |
| `trail_{slug}` | A trail page. Cut the slug to 20 characters: see the limit below |
| `trails` | `trails.html` |
| `steps` | `how-many-steps.html` |

How the tag is written:

- App Store: `https://apps.apple.com/app/apple-store/id6787276123?pt=129119775&ct={TAG}&mt=8`
  (`pt` is the provider token. `ct` is the campaign token.)
- Google Play: `https://play.google.com/store/apps/details?id=com.watchwalks.companion&referrer=utm_source%3Dwatchwalks.com%26utm_medium%3Dwebsite%26utm_campaign%3D{TAG}`
- Garmin Connect IQ takes no tag: `https://apps.garmin.com/apps/8a304638-5308-468a-b47b-b08c863c8950`

**The social suffix.** Social posts link to pages with `?utm_source=pinterest`, `instagram`,
`facebook` or `youtube`. `store.js` reads that one field from the page address and adds `_pin`,
`_ig`, `_fb` or `_yt` to the tag on every `a[data-store="ios"]`, `a[data-store="android"]` and
`a[data-store="auto"]` on the page. `get.html?utm_source=instagram` gives links tagged `get_ig`.
Any other value, or none, leaves the links as written. Nothing is stored and no cookie is set.
With JavaScript off the links keep the plain tag.

**The limit.** Apple allows a campaign token of up to 30 characters: letters, digits, spaces and
some punctuation (read 12 December 2026 at
`https://developer.apple.com/help/app-store-connect/view-app-analytics/manage-campaigns`). We use
letters, digits, `_` and `-` only. The longest suffix is 4 characters, so **a tag written in the
HTML must be 26 characters or fewer**. For a trail page that is `trail_` plus the first 20
characters of the slug. `store.js` cuts a longer base tag so that base plus suffix is never over
30 (`WWStore.TAG_MAX`), but a tag over 30 in the static HTML is not repaired with JavaScript off.

`WWStore.url("ios" | "android" | "garmin", tag)` builds an address in script, with the suffix
added. `WWStore.tag(tag)` returns the tag as it will be sent.

## Fix round 1, 12 December 2026

- **The header button.** `<a class="btn-nav" data-store="auto" data-ct="home_nav" href="#get">` on the
  home page, and `data-ct="nav"` with `href="get.html"` on the other pages. A generator that copies
  the header from `index.html` should set `href="{P}get.html"` and its own page tag in `data-ct`.
- **The old join pages** (`join-apple.html`, `join-garmin.html`, `join-wearos.html`,
  `coming-soon.html`) are indexable again. Each keeps its 0 second refresh, its canonical to
  `get.html` and its visible link.
- **The Open Graph image source** is `src/og/og-machu-picchu.html`, rendered by `src/og/render.py`.
