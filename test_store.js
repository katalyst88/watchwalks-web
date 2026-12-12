/* Check for store.js and arrive.js. Run: node test_store.js   (exits 1 on any failure)
   It loads both scripts with a stand-in page and checks the campaign tag mapping, Apple's
   30 character limit, and the days rule. It opens no network connection. */
'use strict';
var fs = require('fs'), path = require('path'), vm = require('vm');
var fails = 0;
function eq(got, want, what) {
  var ok = JSON.stringify(got) === JSON.stringify(want);
  if (!ok) fails++;
  console.log((ok ? 'ok   ' : 'FAIL ') + what + (ok ? '' : '\n       got  ' + JSON.stringify(got) + '\n       want ' + JSON.stringify(want)));
}
function load(search, ua, links) {
  var doc = {
    documentElement: { className: '' }, readyState: 'complete',
    querySelectorAll: function (sel) {
      if (sel.indexOf('data-store') < 0) return [];
      return (links || []).filter(function (a) {
        return sel.indexOf('"auto"') > -1 ? a.store === 'auto' : (a.store === 'ios' || a.store === 'android');
      });
    },
    addEventListener: function () {}
  };
  var replaced = [];
  var ctx = { document: doc, navigator: { userAgent: ua || 'Mozilla/5.0 (Windows NT 10.0)', maxTouchPoints: 0 },
              location: { search: search, pathname: '/get.html', replace: function (u) { replaced.push(u); } } };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname, 'store.js'), 'utf8'), ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname, 'arrive.js'), 'utf8'), ctx);
  ctx._replaced = replaced; ctx._doc = doc;
  return ctx;
}
function link(store, href, ct) {
  return { store: store, href: href, ct: ct,
           getAttribute: function (n) { return n === 'href' ? this.href : n === 'data-ct' ? this.ct : null; },
           setAttribute: function (n, v) { if (n === 'href') this.href = v; } };
}
var IOS = 'https://apps.apple.com/app/apple-store/id6787276123?pt=129119775&ct=get&mt=8';
var AND = 'https://play.google.com/store/apps/details?id=com.watchwalks.companion&referrer=utm_source%3Dwatchwalks.com%26utm_medium%3Dwebsite%26utm_campaign%3Dget';

// 1. The four sources, and everything else.
[['pinterest', '_pin'], ['instagram', '_ig'], ['facebook', '_fb'], ['youtube', '_yt'], ['Instagram', '_ig'],
 ['tiktok', ''], ['', ''], ['instagram2', ''], ['constructor', '']].forEach(function (c) {
  eq(load('?utm_source=' + c[0] + '&utm_medium=bio').WWStore.suffix(), c[1], 'utm_source=' + c[0] + ' gives "' + c[1] + '"');
});
eq(load('').WWStore.suffix(), '', 'no query gives no suffix');
eq(load('?x=1&utm_source=facebook').WWStore.suffix(), '_fb', 'utm_source after another field');
eq(load('?my_utm_source=facebook').WWStore.suffix(), '', 'a field that only ends in utm_source is ignored');

// 2. get.html?utm_source=instagram: static links become get_ig. Any other value leaves them.
var a = link('ios', IOS), b = link('android', AND);
load('?utm_source=instagram', null, [a, b]);
eq(a.href, IOS.replace('ct=get', 'ct=get_ig'), 'App Store link retagged to get_ig');
eq(b.href, AND.replace('utm_campaign%3Dget', 'utm_campaign%3Dget_ig'), 'Play link retagged to get_ig');
a = link('ios', IOS); b = link('android', AND);
load('?utm_source=newsletter', null, [a, b]);
eq([a.href, b.href], [IOS, AND], 'another utm_source leaves both links as written');

// 3. The one button goes to the visitor's store, with the suffix.
var one = link('auto', 'get.html', 'home_hero');
load('?utm_source=pinterest', 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)', [one]);
eq(one.href, 'https://apps.apple.com/app/apple-store/id6787276123?pt=129119775&ct=home_hero_pin&mt=8', 'auto button on an iPhone from Pinterest');
one = link('auto', 'get.html', 'home_hero');
load('', 'Mozilla/5.0 (Linux; Android 15; Pixel 9)', [one]);
eq(one.href.indexOf('utm_campaign%3Dhome_hero') > -1 && one.href.indexOf('play.google.com') > -1, true, 'auto button on Android, no source');
one = link('auto', 'get.html', 'home_hero');
load('?utm_source=facebook', null, [one]);
eq(one.href, 'get.html', 'auto button on a desktop keeps get.html');

// 4. Apple's limit: 30 characters, suffix kept, never doubled.
var S = load('').WWStore;
eq(S.TAG_MAX, 30, 'TAG_MAX is 30');
var long = S._tagWith('trail_last-degree-to-the-south-pole', '_pin');
eq([long, long.length], ['trail_last-degree-to-the-s_pin', 30], 'a long tag is cut to 30 with its suffix kept');
eq(S._tagWith('get_ig', '_ig'), 'get_ig', 'a suffix is never added twice');
eq(S._tagWith('bad tag!&x', ''), 'badtagx', 'unsafe characters are dropped');
['home_hero', 'home_arrive', 'home_sticky', 'get', 'challenges', 'faq', 'setup', 'other'].forEach(function (t) {
  ['_pin', '_ig', '_fb', '_yt'].forEach(function (s) {
    if (S._tagWith(t, s) !== t + s || (t + s).length > 30) { fails++; console.log('FAIL ' + t + s); }
  });
});
console.log('ok   every page tag takes every suffix whole, within 30');

// 5. The QR address forwards a phone, and only a phone.
eq(load('?go=1', 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)')._replaced.length, 1, 'get.html?go=1 forwards an iPhone');
eq(load('?go=1')._replaced.length, 0, 'get.html?go=1 does not forward a desktop');

// 6. The days rule.
var A = load('').WWArrive;
eq([A.days(43, 5000), A.days(43, 3000), A.days(36, 5000), A.days(45, 5000), A.days(780, 5000)], [12, 20, 10, 13, 217], 'days: 43 km is 12 and 20, 36 km is exactly 10, 45 km rounds up to 13, 780 km is 217');
eq([A.clean('3,000'), A.clean('5000 steps'), A.clean('12'), A.clean('abc'), A.clean('70000')], [3000, 5000, 0, 0, 0], 'clean() reads typed numbers and refuses silly ones');
eq([A.steps(43), A.steps(780), A.steps(36), A.steps(0.72)], [59723, 1083334, 50000, 1000], 'steps: rounded up, 43 km is 59,723, 780 km is 1,083,334, 36 km is exactly 50,000');
var from = new Date(2026, 11, 12);
eq(A.date(20, from).getDate() + '/' + (A.date(20, from).getMonth() + 1), '1/1', '20 days after 12 December is 1 January');
eq(A.format(new Date(2026, 11, 24)), 'Thursday 24 December', 'format() is weekday, day, month in the page language');
eq([A.span(12), A.span(217), A.span(983)], ['12 days', 'about 7 months', 'about 2 years 8 months'], 'span() wording');

console.log(fails ? '\n' + fails + ' FAILED' : '\nall passed');
process.exit(fails ? 1 : 0);
