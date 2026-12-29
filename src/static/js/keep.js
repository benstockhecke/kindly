/* Keeps what was typed when a form comes back with an error (usability review,
   ADR-0086). Many forms answer with a redirect and a message; without this the
   input was gone. Before sending, the form's fields are put into this tab's
   sessionStorage (in the browser only, never on the server). If the next page
   shows an error, the same form is filled in again, opened and focused;
   otherwise the copy is deleted at once. Passwords and files are never kept,
   hidden fields only when they say so (data-keep): the diary's "this slider
   was set" (UXP-01). Restored values send an "input" event marked
   kindlyRestore, so a script can tell it from a person's own touch. */
(function () {
  "use strict";
  var KEY = "kindly-kept-form";
  var MAX_AGE = 120000; /* two minutes */
  var RELOGIN_AGE = 1800000; /* half an hour to sign in again */

  function keyOf(form) {
    var action = form.querySelector('input[type="hidden"][name="action"]');
    var forms = Array.prototype.filter.call(document.querySelectorAll('form[method="post" i]'), function (f) {
      return (f.getAttribute("action") || "") === (form.getAttribute("action") || "");
    });
    return [location.pathname, form.getAttribute("action") || "", action ? action.value : "", forms.indexOf(form)].join("|");
  }

  function keepable(el) {
    if (!el.name || el.disabled) return false;
    var type = (el.type || "").toLowerCase();
    if (type === "hidden") return el.hasAttribute("data-keep");
    return ["password", "file", "submit", "button", "reset"].indexOf(type) < 0 && el.name !== "csrfmiddlewaretoken";
  }

  function save(form, relogin) {
    if (!form || (form.method || "").toLowerCase() !== "post" || form.hasAttribute("data-no-keep")) return;
    if (form.querySelector('input[type="password"]')) return;
    var values = [];
    Array.prototype.forEach.call(form.elements, function (el) {
      if (!keepable(el)) return;
      if (el.type === "checkbox" || el.type === "radio") values.push([el.name, el.value, el.checked]);
      else if (el.tagName === "SELECT" && el.multiple) values.push([el.name, Array.prototype.filter.call(el.options, function (o) { return o.selected; }).map(function (o) { return o.value; })]);
      else values.push([el.name, el.value]);
    });
    try { sessionStorage.setItem(KEY, JSON.stringify({ key: keyOf(form), at: Date.now(), values: values, relogin: !!relogin })); } catch (err) { /* full or off */ }
  }
  document.addEventListener("submit", function (e) { save(e.target, false); }, true);

  /* The session ran out on this page (session.js, B01): keep the form the person was working in. */
  var lastForm = null;
  document.addEventListener("focusin", function (e) { var f = e.target.closest && e.target.closest("form"); if (f && !f.closest("dialog")) lastForm = f; });
  document.addEventListener("kindly:keep-all", function () { save(lastForm, true); });

  function restore() {
    var raw, kept;
    try { raw = sessionStorage.getItem(KEY); } catch (err) { return; }
    if (!raw) return;
    try { kept = JSON.parse(raw); } catch (err) { kept = null; }
    var form = kept && Array.prototype.filter.call(document.querySelectorAll('form[method="post" i]'), function (f) {
      return keyOf(f) === kept.key;
    })[0];
    var signIn = document.querySelector('form[action*="/accounts/login/"]');
    /* Signed out on the way (B01): through the sign-in and the second factor, the copy waits for its page. */
    if (kept && !form && (signIn || kept.relogin) && Date.now() - kept.at < RELOGIN_AGE) {
      kept.relogin = true;
      try { sessionStorage.setItem(KEY, JSON.stringify(kept)); } catch (err) { /* off */ }
      return;
    }
    try { sessionStorage.removeItem(KEY); } catch (err) { return; }
    if (!kept || !form) return;
    if (kept.relogin) { if (Date.now() - kept.at > RELOGIN_AGE) return; }
    else if (!document.querySelector('.messages [role="alert"]') || Date.now() - kept.at > MAX_AGE) return;
    var seen = {};
    function isHidden(v) {
      return Array.prototype.some.call(form.elements, function (el) { return el.name === v[0] && el.type === "hidden"; });
    }
    /* hidden state first, so a slider's own script sees it when its value comes back */
    kept.values.filter(isHidden).concat(kept.values.filter(function (v) { return !isHidden(v); })).forEach(function (v) {
      var name = v[0];
      var fields = Array.prototype.filter.call(form.elements, function (el) { return el.name === name && keepable(el); });
      if (!fields.length) return;
      if (v.length === 3) {
        fields.forEach(function (el) { if (el.value === v[1]) el.checked = v[2]; });
        return;
      }
      var i = seen[name] || 0; seen[name] = i + 1;
      var el = fields[i] || fields[0];
      if (el.tagName === "SELECT" && el.multiple && Array.isArray(v[1])) {
        Array.prototype.forEach.call(el.options, function (o) { o.selected = v[1].indexOf(o.value) >= 0; });
      } else if (el.type === "hidden") {
        el.value = v[1];
      } else if (el.type !== "checkbox" && el.type !== "radio") {
        el.value = v[1];
        var restored = new Event("input", { bubbles: true });
        restored.kindlyRestore = true;
        el.dispatchEvent(restored);
      }
    });
    for (var p = form.parentElement; p; p = p.parentElement) { if (p.tagName === "DETAILS") p.open = true; }
    form.classList.add("is-kept");
    var first = Array.prototype.filter.call(form.elements, function (el) { return keepable(el) && el.type !== "checkbox" && el.type !== "radio"; })[0];
    /* the field the refusal is about (core/said.py: refuse; request, 2026-12-13: marked, its reason beside it */
    var said = document.querySelector('.messages [role="alert"][data-field]');
    var wrong = said && Array.prototype.filter.call(form.elements, function (el) { return el.name === said.getAttribute("data-field"); })[0];
    if (wrong) {
      wrong.setAttribute("aria-invalid", "true");
      var reason = document.createElement("span");
      reason.className = "field-error";
      reason.id = "kept-refused";
      reason.textContent = said.textContent;
      wrong.setAttribute("aria-describedby", reason.id);
      wrong.insertAdjacentElement("afterend", reason);
      for (var q = wrong.parentElement; q; q = q.parentElement) { if (q.tagName === "DETAILS") q.open = true; }
      first = wrong;
    }
    if (first) { first.focus({ preventScroll: true }); form.scrollIntoView({ block: "center" }); }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", restore); else restore();
})();
