/* Warns before the session ends for inactivity (test of 2026-12-07, B01; WCAG 2.2.1):
   two minutes before, a dialog offers "Stay signed in", which counts as activity on
   the server. Typing on a page sends nothing, so without this a long diary entry
   could end in the sign-in page. If the time runs out anyway, the dialog says so;
   keep.js keeps what was typed in this tab and fills it in after signing in again. */
(function () {
  "use strict";
  var body = document.body, dialog = document.querySelector("[data-session-dialog]");
  if (!dialog || !body.dataset.sessionLeft || typeof dialog.showModal !== "function") return;
  var WARN = 120; /* seconds before the end */
  var text = dialog.querySelector("[data-session-text]"), stay = dialog.querySelector("[data-session-stay]");
  var login = dialog.querySelector("[data-session-login]");
  var ends, timer;
  /* a browser's timer holds at most about 24.8 days; a longer one (a trusted device, ADR-0184) fires at once */
  var LONGEST = 2147483647;

  function wait(fn, ms) {
    clearTimeout(timer);
    if (ms > LONGEST) timer = setTimeout(function () { wait(fn, ms - LONGEST); }, LONGEST);
    else timer = setTimeout(fn, Math.max(0, ms));
  }

  function schedule(left) {
    ends = Date.now() + left * 1000;
    wait(warn, (left - WARN) * 1000);
  }

  function warn() {
    var left = (ends - Date.now()) / 1000;
    if (left <= 0) return ended();
    if (!dialog.open) dialog.showModal();
    stay.focus();
    wait(ended, left * 1000);
  }

  function ended() {
    text.textContent = text.dataset.ended;
    stay.hidden = true;
    login.hidden = false;
    login.href = login.getAttribute("href").split("?")[0] + "?next=" + encodeURIComponent(location.pathname + location.search);
    if (!dialog.open) dialog.showModal();
    login.focus();
    /* the input of every form on this page is kept for after signing in (keep.js) */
    document.dispatchEvent(new CustomEvent("kindly:keep-all"));
  }

  stay.addEventListener("click", function () {
    fetch(body.dataset.keepAlive, { method: "POST", credentials: "same-origin",
                                    headers: { "X-CSRFToken": body.dataset.csrf, "Accept": "application/json" } })
      .then(function (r) { return r.ok ? r.json() : Promise.reject(r.status); })
      .then(function (data) {
        if (data.left <= WARN) { text.textContent = text.dataset.final; stay.hidden = true; schedule(data.left); return; }
        dialog.close();
        schedule(data.left);
      })
      .catch(ended);
  });
  /* the dialog can be closed with Escape; it comes back at the end */
  dialog.addEventListener("cancel", function () { wait(ended, ends - Date.now()); });
  /* the app (ADR-0162) changes pages without loading one: each answer of the API says how long the session lasts */
  document.addEventListener("kindly:session", function (event) {
    var left = Number(event.detail);
    if (!dialog.open && left > 0) schedule(left);
  });
  schedule(parseInt(body.dataset.sessionLeft, 10));
})();
