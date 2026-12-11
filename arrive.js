/* arrive.js: turns a daily step count into days and an arrival date. No network, no storage.

   THE DAYS RULE (the same rule the trail page generator uses, see INSTALL_BLOCK.md):
     one step is 0.72 m, so a day of walking is steps x 0.00072 km
     days = trail km / km a day, ROUNDED UP
     arrival date = today + days
   5,000 steps a day is 3.6 km. The Inca Trail is 43 km, so 12 days. At 3,000 it is 20 days.

   Contract:

     WWArrive.days(km, steps)     whole days, rounded up. Integer arithmetic, so 36 km at 5,000
                                  steps is exactly 10 and never 11.
     WWArrive.date(days, from)    a Date, "from" (default today) plus that many days
     WWArrive.format(date)        "Wednesday 23 December", with the year added when it is not this year
     WWArrive.span(days)          "12 days", "about 7 months", "about 2 years 8 months"
     WWArrive.clean(text)         a step count from what was typed ("3,000" gives 3000), or 0 if
                                  it is not a number from 500 to 60,000
     WWArrive.DEFAULT_STEPS       5000

   Markup. One block holds one field and any number of things to fill:

     <div data-arrive data-km="43">
       <p data-arrive-fallback>shown with JavaScript off, removed when the script runs</p>
       <div data-arrive-live hidden>          shown when the script runs
         <input data-arrive-steps inputmode="numeric" value="5,000">
         <span data-arrive-echo></span>       the step count as typed, "5,000"
         <span data-arrive-days></span>       "12"
         <span data-arrive-span></span>       "12 days" or "about 7 months"
         <time data-arrive-date></time>       "Wednesday 23 December", datetime set
       </div>
     </div>

   A filled element takes its distance from the nearest ancestor with data-km, so a table can put
   data-km on each row and share one field: the steps hub does this. An element with
   data-arrive-day="N" inside a data-km row shows "Day N" for a landmark at that distance.
   A count outside 500 to 60,000 leaves the last good answer on screen and sets
   aria-invalid on the field.
*/
(function () {
  'use strict';

  var DEFAULT_STEPS = 5000;
  var MIN = 500, MAX = 60000;

  function days(km, steps) {
    /* km x 100000 and steps x 72 are both whole numbers in the same unit (centimetres), so the
       division is exact where it should be. */
    var cm = Math.round(Number(km) * 100000);
    var perDay = Math.round(Number(steps)) * 72;
    if (!(cm > 0) || !(perDay > 0)) return 0;
    return Math.ceil(cm / perDay - 1e-9);
  }

  function date(n, from) {
    var d = from ? new Date(from.getTime()) : new Date();
    d.setHours(12, 0, 0, 0);
    d.setDate(d.getDate() + n);
    return d;
  }

  function format(d) {
    var opts = { weekday: 'long', day: 'numeric', month: 'long' };
    if (d.getFullYear() !== new Date().getFullYear()) opts.year = 'numeric';
    try { return d.toLocaleDateString(undefined, opts); }
    catch (e) { return d.toDateString(); }
  }

  function span(n) {
    if (n < 60) return n + (n === 1 ? ' day' : ' days');
    var months = Math.round(n / 30.44);
    if (months < 24) return 'about ' + months + ' months';
    var y = Math.floor(months / 12), m = months % 12;
    return 'about ' + y + ' years' + (m ? ' ' + m + (m === 1 ? ' month' : ' months') : '');
  }

  function clean(text) {
    var n = parseInt(String(text).replace(/[^0-9]/g, ''), 10);
    return (n >= MIN && n <= MAX) ? n : 0;
  }

  function group(n) {
    return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }

  function iso(d) {
    function two(x) { return (x < 10 ? '0' : '') + x; }
    return d.getFullYear() + '-' + two(d.getMonth() + 1) + '-' + two(d.getDate());
  }

  function kmFor(el, block) {
    var row = el.closest ? el.closest('[data-km]') : null;
    return parseFloat((row || block).getAttribute('data-km'));
  }

  function each(block, sel, fn) {
    var list = block.querySelectorAll(sel);
    for (var i = 0; i < list.length; i++) fn(list[i]);
  }

  function fill(block, steps) {
    each(block, '[data-arrive-echo]', function (el) { el.textContent = group(steps); });
    each(block, '[data-arrive-days]', function (el) { el.textContent = group(days(kmFor(el, block), steps)); });
    each(block, '[data-arrive-span]', function (el) { el.textContent = span(days(kmFor(el, block), steps)); });
    each(block, '[data-arrive-day]', function (el) { el.textContent = 'Day ' + group(days(kmFor(el, block), steps)); });
    each(block, '[data-arrive-date]', function (el) {
      var d = date(days(kmFor(el, block), steps));
      el.textContent = format(d);
      if (el.tagName === 'TIME') el.setAttribute('datetime', iso(d));
    });
  }

  function bind(block) {
    var field = block.querySelector('[data-arrive-steps]');
    each(block, '[data-arrive-fallback]', function (el) { el.hidden = true; });
    each(block, '[data-arrive-live]', function (el) { el.hidden = false; });
    var start = (field && clean(field.value)) || DEFAULT_STEPS;
    fill(block, start);
    if (!field) return;
    field.addEventListener('input', function () {
      var n = clean(field.value);
      if (n) { field.removeAttribute('aria-invalid'); fill(block, n); }
      else field.setAttribute('aria-invalid', 'true');
    });
    field.addEventListener('blur', function () {
      var n = clean(field.value);
      if (n) field.value = group(n);
    });
  }

  window.WWArrive = {
    DEFAULT_STEPS: DEFAULT_STEPS, days: days, date: date, format: format, span: span, clean: clean
  };

  function start() {
    var blocks = document.querySelectorAll('[data-arrive]');
    for (var i = 0; i < blocks.length; i++) bind(blocks[i]);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();
})();
