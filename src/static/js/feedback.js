// Reports from the beta (ADR-0074, ADR-0110). One text field; on request an
// image of the page: its HTML as the person saw it, without scripts,
// hidden fields (CSRF token) and anything typed into fields, gzip-compressed.
(function () {
  "use strict";
  var dialog = document.getElementById("feedback-dialog");
  if (!dialog) return;
  var form = dialog.querySelector("form");
  var text = form.elements.text;
  var withImage = form.elements.with_snapshot;
  var status = form.querySelector(".feedback-status");
  var words = form.querySelector("[data-sent]").dataset;
  var KEY = "kindly-feedback-snapshot";
  var page = null;  // taken when the dialog opens: the page as it was

  function snapshot() {
    var scroll = window.scrollY || 0;
    var clone = document.documentElement.cloneNode(true);
    clone.querySelectorAll("script, noscript, template, iframe, object, embed, #feedback-dialog, #kindly-assistant, " +
      "input[type=hidden], meta[http-equiv], base, link[rel=preload], link[rel=modulepreload]").forEach(function (n) { n.remove(); });
    // What was typed stays out; ticks and choices show the state of the page.
    var live = document.querySelectorAll("input, select");
    var copies = clone.querySelectorAll("input, select");
    clone.querySelectorAll("input[type=password]").forEach(function (i) { i.removeAttribute("value"); });
    if (live.length === copies.length) {
      live.forEach(function (el, i) {
        var copy = copies[i];
        if (el.type === "checkbox" || el.type === "radio") {
          if (el.checked) copy.setAttribute("checked", ""); else copy.removeAttribute("checked");
        } else if (el.tagName === "SELECT") {
          Array.prototype.forEach.call(copy.options, function (o, j) {
            if (el.options[j] && el.options[j].selected) o.setAttribute("selected", ""); else o.removeAttribute("selected");
          });
        }
      });
    }
    clone.querySelectorAll("*").forEach(function (el) {
      Array.prototype.slice.call(el.attributes).forEach(function (a) {
        if (/^on/i.test(a.name) || a.name === "nonce") el.removeAttribute(a.name);
      });
    });
    // A mark where the person had scrolled to; the administration opens the
    // image there (#kindly-view), without any script.
    var mark = document.createElement("div");
    mark.id = "kindly-view";
    mark.setAttribute("style", "position:absolute;left:0;width:1px;height:1px;top:" + scroll + "px");
    var body = clone.querySelector("body");
    if (body) body.appendChild(mark);
    return {html: "<!DOCTYPE html>\n" + clone.outerHTML, scroll: scroll};
  }

  function gzip(html) {
    var blob = new Blob([html], {type: "text/html"});
    if (!("CompressionStream" in window)) return Promise.resolve(blob);
    return new Response(blob.stream().pipeThrough(new CompressionStream("gzip"))).blob();
  }

  document.addEventListener("click", function (event) {
    if (event.target.closest("[data-feedback-open]")) {
      page = snapshot();
      withImage.checked = localStorage.getItem(KEY) === "yes";
      status.textContent = "";
      dialog.showModal();
      text.focus();
    } else if (event.target.closest("[data-feedback-close]")) {
      dialog.close();
    }
  });

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    if (!text.value.trim()) { text.focus(); return; }
    localStorage.setItem(KEY, withImage.checked ? "yes" : "no");
    var data = new FormData(form);
    data.append("path", location.pathname + location.search);
    data.append("viewport", window.innerWidth + "x" + window.innerHeight);
    data.append("scroll", page ? page.scroll : 0);
    var button = form.querySelector("button[type=submit]");
    button.disabled = true;
    status.textContent = words.sending;
    var ready = withImage.checked && page ? gzip(page.html).then(function (blob) {
      data.append("snapshot", blob, "page.html.gz");
    }) : Promise.resolve();
    ready.then(function () {
      return fetch(form.action, {method: "POST", body: data, credentials: "same-origin"});
    }).then(function (response) {
      if (!response.ok) throw new Error(response.status);
      status.textContent = words.sent;
      text.value = "";
      setTimeout(function () { dialog.close(); }, 1800);
    }).catch(function () {
      status.textContent = words.failed;
    }).then(function () { button.disabled = false; });
  });
})();
