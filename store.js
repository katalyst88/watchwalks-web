/* store.js: store links for watchwalks.com.
   It sets no cookie, stores nothing and sends nothing anywhere. It only edits links on the page.

   Every store link in the HTML is already a full, tagged address, so the page works with
   JavaScript off. Once the page has loaded this script does four small things:

   1. Marks <html> with the visitor's platform: class "ww-ios", "ww-android" or "ww-other".
      styles.css uses it to show the matching store badge first and to hide the QR code on phones.
   2. Points every a[data-store="auto"] at the visitor's own store. On a desktop the link keeps
      the address it has in the HTML (get.html).
   3. Carries a social source through to the store. If the page address has utm_source set to
      pinterest, instagram, facebook or youtube, the campaign tag on every App Store and Play
      link on the page gains _pin, _ig, _fb or _yt. "get" becomes "get_ig". Any other value, or
      none, leaves the links as written. Only the stores' own campaign fields are used: ct on the
      App Store and utm_campaign inside referrer on Google Play.
   4. Sends a phone that scanned the QR code (get.html?go=1) straight to its store.
   5. Closes the phone menu. The menu is a <details>, and a browser does not close one on Escape,
      on a tap outside it, or when a link inside it scrolls the same page. Every page with the
      menu loads this file.

   Contract, used by the trail pages too:

     WWStore.platform()          "ios" | "android" | "other"
     WWStore.url(store, tag)     store is "ios", "android" or "garmin". tag is the campaign tag:
                                 letters, digits, "_" and "-" only. Garmin takes no tag and
                                 returns its plain address. The social suffix is added for you.
     WWStore.tag(tag)            the tag as it will be sent: cleaned, suffixed, cut to TAG_MAX
     WWStore.suffix()            "_pin" | "_ig" | "_fb" | "_yt" | ""
     WWStore.TAG_MAX             30. Apple's limit for a campaign token (ct), read 12 December 2026
                                 from developer.apple.com/help/app-store-connect/view-app-analytics/
                                 manage-campaigns. A base tag is cut so that base plus
                                 suffix never passes it.
     WWStore.APPLE_ID, WWStore.PLAY_ID, WWStore.GARMIN_URL

   Markup it reads:

     <a data-store="auto" data-ct="home_hero" href="get.html">...</a>
     <a data-store="ios" href="(full tagged App Store address)">...</a>
     <a data-store="android" href="(full tagged Play address)">...</a>
*/
(function () {
  'use strict';

  var APPLE_ID = '6787276123';
  var APPLE_PROVIDER = '129119775';
  var PLAY_ID = 'com.watchwalks.companion';
  var GARMIN_URL = 'https://apps.garmin.com/apps/8a304638-5308-468a-b47b-b08c863c8950';
  var TAG_MAX = 30;
  var SOURCES = { pinterest: '_pin', instagram: '_ig', facebook: '_fb', youtube: '_yt' };

  function suffixFor(search) {
    var m = /(?:^|[?&])utm_source=([^&#]*)/.exec(String(search || ''));
    if (!m) return '';
    var v;
    try { v = decodeURIComponent(m[1]); } catch (e) { v = m[1]; }
    v = v.toLowerCase();
    return Object.prototype.hasOwnProperty.call(SOURCES, v) ? SOURCES[v] : '';
  }

  var SUFFIX = suffixFor(typeof location !== 'undefined' ? location.search : '');

  /* Clean a base tag, add the suffix once, keep the whole within Apple's limit. */
  function tagWith(tag, suffix) {
    var t = String(tag || 'other').replace(/[^A-Za-z0-9_-]/g, '') || 'other';
    if (!suffix) return t.slice(0, TAG_MAX);
    if (t.slice(-suffix.length) === suffix) return t.slice(0, TAG_MAX);
    return t.slice(0, TAG_MAX - suffix.length) + suffix;
  }

  function tag(t) { return tagWith(t, SUFFIX); }

  function build(store, sentTag) {
    if (store === 'ios') {
      return 'https://apps.apple.com/app/apple-store/id' + APPLE_ID +
             '?pt=' + APPLE_PROVIDER + '&ct=' + sentTag + '&mt=8';
    }
    if (store === 'android') {
      return 'https://play.google.com/store/apps/details?id=' + PLAY_ID +
             '&referrer=' + encodeURIComponent(
               'utm_source=watchwalks.com&utm_medium=website&utm_campaign=' + sentTag);
    }
    if (store === 'garmin') return GARMIN_URL;
    return 'https://watchwalks.com/get.html';
  }

  function url(store, t) { return build(store, tag(t)); }

  /* The campaign tag already written in a store address, or "" if it has none. */
  function tagIn(href) {
    var m = /[?&]ct=([A-Za-z0-9_-]+)/.exec(href) ||
            /utm_campaign(?:%3D|=)([A-Za-z0-9_-]+)/i.exec(href);
    return m ? m[1] : '';
  }

  /* The same address with the suffix on its tag. Addresses with no tag come back unchanged. */
  function retag(href, suffix) {
    var old = tagIn(href);
    if (!old || !suffix) return href;
    var next = tagWith(old, suffix);
    return href.replace(/([?&]ct=)[A-Za-z0-9_-]+/, '$1' + next)
               .replace(/(utm_campaign(?:%3D|=))[A-Za-z0-9_-]+/i, '$1' + next);
  }

  function platform() {
    var ua = navigator.userAgent || '';
    if (/Android/i.test(ua)) return 'android';
    if (/iPhone|iPad|iPod/i.test(ua)) return 'ios';
    /* An iPad that asks for the desktop site calls itself a Mac. It is the only Mac with touch. */
    if (/Macintosh/i.test(ua) && navigator.maxTouchPoints > 1) return 'ios';
    return 'other';
  }

  window.WWStore = {
    APPLE_ID: APPLE_ID, PLAY_ID: PLAY_ID, GARMIN_URL: GARMIN_URL, TAG_MAX: TAG_MAX,
    url: url, tag: tag, platform: platform,
    suffix: function () { return SUFFIX; },
    /* For the check script only. They take the suffix as an argument and read nothing else. */
    _suffixFor: suffixFor, _tagWith: tagWith, _retag: retag, _tagIn: tagIn
  };

  var p = platform();
  document.documentElement.className += ' ww-' + p;

  function wire() {
    var i, list = document.querySelectorAll('a[data-store="auto"]');
    for (i = 0; i < list.length; i++) {
      if (p !== 'other') list[i].href = url(p, list[i].getAttribute('data-ct'));
    }
    if (!SUFFIX) return;
    list = document.querySelectorAll('a[data-store="ios"], a[data-store="android"]');
    for (i = 0; i < list.length; i++) {
      list[i].setAttribute('href', retag(list[i].getAttribute('href'), SUFFIX));
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wire);
  else wire();

  /* The phone menu. refocus is true for Escape, so the keyboard lands back on the button. */
  function closeMenus(refocus, keep) {
    var list = document.querySelectorAll('details.mnav[open]');
    for (var i = 0; i < list.length; i++) {
      if (list[i] === keep) continue;
      list[i].removeAttribute('open');
      var button = list[i].querySelector('summary');
      if (refocus && button && button.focus) button.focus();
    }
  }
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' || e.key === 'Esc') closeMenus(true);
  });
  document.addEventListener('click', function (e) {
    var t = e.target;
    var menu = t && t.closest ? t.closest('details.mnav') : null;
    /* A link in the panel closes it too: an in-page link would otherwise leave it over the page. */
    var onLink = t && t.closest ? t.closest('.mnav-panel a') : null;
    closeMenus(false, menu && !onLink ? menu : null);
  });

  /* The QR code on the desktop pages encodes https://watchwalks.com/get.html?go=1 */
  if (p !== 'other' && /(^|[?&])go=1(&|$)/.test(location.search) &&
      /(^|\/)get\.html$/.test(location.pathname)) {
    location.replace(url(p, 'get'));
  }
})();
