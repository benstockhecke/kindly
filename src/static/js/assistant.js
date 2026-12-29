/* The assistant chat (ADR-0083, ADR-0186): opened from its place in the menu or the bar and from "Assistant" in
   the head (Ctrl/Cmd+K); on a phone the whole screen, on wider screens a side panel that moves the page aside. The page sends the question and polls the
   answer while the assistant process writes it. Text from the model is
   only ever inserted as text (never as HTML). */
(function () {
  "use strict";
  /* Settings page: choose all or none of a package's areas */
  document.querySelectorAll("[data-package-all], [data-package-none]").forEach(function (b) {
    b.addEventListener("click", function () {
      var on = b.hasAttribute("data-package-all");
      b.closest("fieldset").querySelectorAll('input[name="area"]').forEach(function (c) { c.checked = on; });
    });
  });
  var root = document.querySelector("[data-assistant]");
  if (!root) return;
  var panel = root.querySelector(".assistant-panel");
  var opener = root.querySelector("[data-assistant-open]");
  var badges = document.querySelectorAll("[data-assistant-badge]");
  var log = root.querySelector("[data-assistant-log]");
  var form = root.querySelector("[data-assistant-form]");
  var input = form ? form.querySelector("textarea") : null;
  var t = root.querySelector("[data-assistant-i18n]").dataset;
  var ready = root.dataset.ready === "1";
  var loaded = false, busy = false;
  /* An open window closes with the next page (DR-07). Every [data-assistant-launch] opens it: its place in the
     menu, the bar or "More", and "Assistant" in the head (ADR-0186). */
  document.querySelectorAll("[data-assistant-launch]").forEach(function (b) {
    b.addEventListener("click", function (event) {
      event.preventDefault(); /* a place of the menu is a link to the settings; here it opens the window */
      var more = b.closest("details"); if (more) more.open = false;
      open();
    });
  });

  /* While an answer is written the send button becomes a stop button (request, 2026-12-17 */
  var sendButton = root.querySelector("[data-assistant-send]"), stopButton = root.querySelector("[data-assistant-stop]");
  function setBusy(on) {
    busy = on;
    if (sendButton && stopButton) { sendButton.hidden = on; stopButton.hidden = !on; stopButton.disabled = false; }
  }
  if (stopButton) stopButton.addEventListener("click", function () {
    stopButton.disabled = true;
    post(url("Stop"));  /* the answer ends; the poll shows what was written until then */
  });

  function url(name) { return root.dataset["url" + name]; }
  function messageUrl(id) { return url("Message").replace("00000000-0000-0000-0000-000000000000", id); }

  function post(target, data) {
    var body = new URLSearchParams(data || {});
    return fetch(target, { method: "POST", credentials: "same-origin", body: body,
      headers: { "X-CSRFToken": root.dataset.csrf, "Accept": "application/json" } })
      .then(function (r) { return r.json().then(function (j) { j._status = r.status; return j; }); });
  }
  function postForm(target, data) {
    return fetch(target, { method: "POST", credentials: "same-origin", body: data,
      headers: { "X-CSRFToken": root.dataset.csrf, "Accept": "application/json" } })
      .then(function (r) { return r.json().then(function (j) { j._status = r.status; return j; }); });
  }
  function pictureUrl(id, n) {
    return url("Picture").replace("00000000-0000-0000-0000-000000000000", id).replace(/\/0\/$/, "/" + n + "/");
  }
  function get(target) {
    return fetch(target, { credentials: "same-origin", headers: { "Accept": "application/json" } })
      .then(function (r) { return r.json(); });
  }

  function page() {
    var h1 = document.querySelector("main h1");
    return { page_path: location.pathname, page_title: document.title,
             page_heading: h1 ? h1.textContent.trim().slice(0, 200) : "" };
  }

  /* --- Text: paragraphs, "-" lists, **bold**, plain links ------------------------------------ */
  /* Against prompt injection (ADR-0085): only links to the sources the researcher found and to a few
     known helpers are clickable; any other address stays plain text, so an answer cannot lead the person
     to a page that receives their data in its address. */
  var TRUSTED = ["telefonseelsorge.de", "www.telefonseelsorge.de", "online.telefonseelsorge.de"];
  var allowed = {};
  function linkOk(href) {
    if (allowed[href]) return true;
    try { var u = new URL(href); return u.protocol === "https:" && TRUSTED.indexOf(u.hostname) >= 0 && !u.search; }
    catch (e) { return false; }
  }
  function inline(parent, text) {
    var parts = text.split(/(\*\*[^*]+\*\*|https?:\/\/[^\s)]+)/);
    parts.forEach(function (p) {
      if (!p) return;
      if (/^\*\*[^*]+\*\*$/.test(p)) {
        var b = document.createElement("strong"); b.textContent = p.slice(2, -2); parent.appendChild(b);
      } else if (/^https?:\/\//.test(p) && linkOk(p)) {
        var a = document.createElement("a"); a.href = p; a.textContent = p; a.target = "_blank"; a.rel = "noopener noreferrer";
        parent.appendChild(a);
      } else {
        parent.appendChild(document.createTextNode(p));
      }
    });
  }
  function rich(text) {
    var box = document.createDocumentFragment();
    String(text || "").split(/\n{2,}/).forEach(function (block) {
      var p = null, ul = null;
      block.split("\n").forEach(function (l) {
        if (!l.trim()) return;
        if (/^\s*[-•*]\s+/.test(l)) {
          p = null;
          if (!ul) { ul = document.createElement("ul"); box.appendChild(ul); }
          var li = document.createElement("li"); inline(li, l.replace(/^\s*[-•*]\s+/, "")); ul.appendChild(li);
        } else {
          ul = null;
          if (p) p.appendChild(document.createElement("br"));
          else { p = document.createElement("p"); box.appendChild(p); }
          inline(p, l);
        }
      });
    });
    return box;
  }

  /* --- Messages --------------------------------------------------------------------------------- */
  /* A chart kindly computed at the assistant's wish (assistant/charts.py), drawn like in the analyses (request, 2026-12-15 */
  function chartOf(c) {
    var fig = document.createElement("figure"), cap = document.createElement("figcaption"), box = document.createElement("div");
    fig.className = "assistant-chart"; cap.textContent = c.title; box.className = "assistant-chart-box";
    fig.appendChild(cap); fig.appendChild(box);
    withCharts(function () {  /* once in the page: the chart takes the width it has */
      if (box.isConnected) window.kindlyBoardCharts.draw(box, c.chart, c.periods, { height: 240, noTable: true });
    });
    return fig;
  }

  /* Pages without charts do not load the chart library; the chat brings it and its texts with the first chart. */
  var chartsWaiting = null;
  function withCharts(draw) {
    if (window.kindlyBoardCharts) { setTimeout(draw, 0); return; }
    if (chartsWaiting) { chartsWaiting.push(draw); return; }
    var source = document.querySelector("template[data-assistant-charts]");
    if (!source) return;
    chartsWaiting = [draw];
    document.body.appendChild(source.content.cloneNode(true));
    var kit = document.createElement("script"), charts = document.createElement("script");
    kit.src = source.dataset.kit; charts.src = source.dataset.charts; kit.async = charts.async = false;  /* in order */
    charts.onload = function () { var all = chartsWaiting; chartsWaiting = []; all.forEach(function (f) { f(); }); };
    document.body.appendChild(kit); document.body.appendChild(charts);
  }

  function bubble(m) {
    var el = log.querySelector('[data-id="' + m.id + '"]');
    if (!el) {
      el = document.createElement("div");
      el.dataset.id = m.id;
      log.appendChild(el);
    }
    el.className = "assistant-msg assistant-msg--" + m.role + (m.kind ? " assistant-msg--" + m.kind : "");
    el.textContent = "";
    var who = document.createElement("span");
    who.className = "visually-hidden";
    who.textContent = (m.role === "user" ? t.you : t.assistant) + ": ";
    el.appendChild(who);
    if (m.kind === "crisis") {
      el.setAttribute("role", "alert");
      el.appendChild(rich(m.text));
      var actions = document.createElement("p");
      actions.className = "assistant-crisis-actions";
      [["tel:08001110111", "0800 111 0 111"], ["tel:112", "112"]].forEach(function (n) {
        var a = document.createElement("a"); a.href = n[0]; a.className = "button-small"; a.textContent = n[1]; actions.appendChild(a);
      });
      var plan = document.createElement("a");
      plan.href = root.querySelector("[data-assistant-crisis]").getAttribute("href");
      plan.className = "button-small button-secondary"; plan.textContent = t.crisisPlan;
      actions.appendChild(plan);
      el.appendChild(actions);
      return el;
    }
    if (m.status === "pending" || (m.status === "running" && !m.text)) {
      var dots = document.createElement("p"); dots.className = "assistant-thinking"; dots.textContent = t.thinking;
      el.appendChild(dots);
      return el;
    }
    if (m.status === "error") {
      var err = document.createElement("p"); err.className = "assistant-error"; err.textContent = m.error || t.failed;
      el.appendChild(err);
      return el;
    }
    if (m.images) {  /* the person's photos (request, 2026-12-17 */
      var row = document.createElement("p"); row.className = "assistant-photos";
      for (var n = 0; n < m.images; n++) {
        var img = document.createElement("img");
        img.src = pictureUrl(m.id, n); img.alt = t.photo + " " + (n + 1); img.loading = "lazy";
        row.appendChild(img);
      }
      el.appendChild(row);
    }
    allowed = {};
    (m.sources || []).forEach(function (s) { allowed[s.url] = true; });
    el.appendChild(rich(m.text));
    allowed = {};
    if (m.actions && m.actions.length) {  /* what it did in the calendar itself, with full rights */
      var did = document.createElement("div"), head = document.createElement("p"), list = document.createElement("ul");
      did.className = "assistant-actions"; head.className = "muted small"; head.textContent = t.doneCalendar;
      m.actions.forEach(function (a) { var li = document.createElement("li"); li.textContent = "✓ " + a; list.appendChild(li); });
      did.appendChild(head); did.appendChild(list); el.appendChild(did);
    }
    if (m.stopped) {
      var halt = document.createElement("p"); halt.className = "muted small"; halt.textContent = t.stopped;
      el.appendChild(halt);
    }
    (m.charts || []).forEach(function (c) { el.appendChild(chartOf(c)); });  /* drawn from kindly's numbers */
    if (m.proposal) {
      var pr = document.createElement("p"), no = null;
      var button = document.createElement("button");
      button.type = "button"; button.className = "button-small";
      var task = m.proposal.kind === "task";
      var label = m.proposal.label ? m.proposal.label : task
        ? m.proposal.title + (m.proposal.due ? " (" + t.due + " " + m.proposal.due.split("-").reverse().join(".") + ")" : "") + " – " + m.proposal.service + ", " + m.proposal.target_name
        : m.proposal.name + ": " + String(m.proposal.value).replace(".", ",") + " " + (m.proposal.unit || "") + " (" + m.proposal.date + ")";
      var doneWord = m.proposal.done_button || (task ? t.handed : t.entered);
      if (m.proposal.done) { button.disabled = true; button.textContent = "✓ " + doneWord + " – " + label; }
      else if (m.proposal.declined) { button.disabled = true; button.textContent = "✕ " + t.cancelled + " – " + label; }
      else {
        button.textContent = (m.proposal.button || (task ? t.createTask : t.enter)) + ": " + label;
        /* confirm or cancel right here in the chat (request, 2026-12-15 */
        var no = document.createElement("button");
        no.type = "button"; no.className = "button-small button-secondary"; no.textContent = t.cancel;
        [[button, "confirm/"], [no, "decline/"]].forEach(function (pair) {
          pair[0].addEventListener("click", function () {
            button.disabled = no.disabled = true;
            post(messageUrl(m.id) + pair[1]).then(function (j) {
              if (!j.id) { button.disabled = no.disabled = false; return; }
              bubble(j);
              /* after a confirmation the assistant goes on by itself and says how it went (request, 2026-12-16 */
              if (j.follow) { bubble(j.follow); scrollDown(); poll(j.follow.id); }
            });
          });
        });
      }
      if (m.proposal.lines && m.proposal.lines.length) {  /* what exactly is written, e.g. each exercise for Hevy */
        var lines = document.createElement("ul"); lines.className = "assistant-proposal-lines";
        m.proposal.lines.forEach(function (line) {
          var li = document.createElement("li"); li.textContent = line; lines.appendChild(li);
        });
        el.appendChild(lines);
      }
      pr.appendChild(button);
      if (no) { pr.appendChild(document.createTextNode(" ")); pr.appendChild(no); }
      el.appendChild(pr);
    }
    if (m.ask) el.appendChild(askControls(m));  /* a question to answer with a tap or a field (ADR-0176) */
    if ((m.sources && m.sources.length) || (m.sent && m.sent.length)) {
      var more = document.createElement("details"); more.className = "assistant-more";
      var sum = document.createElement("summary");
      sum.textContent = [m.sources.length ? t.sources : "", m.sent.length ? t.sent : ""].filter(Boolean).join(" · ");
      more.appendChild(sum);
      if (m.sources.length) {
        var ul = document.createElement("ul");
        m.sources.forEach(function (s) {
          var li = document.createElement("li"), a = document.createElement("a");
          if (!/^https?:\/\//.test(s.url)) return;
          a.href = s.url; a.textContent = s.title || s.url; a.target = "_blank"; a.rel = "noopener noreferrer";
          li.appendChild(a); ul.appendChild(li);
        });
        more.appendChild(ul);
      }
      if (m.sent.length) {
        var sent = document.createElement("p"); sent.className = "muted";
        sent.textContent = t.sent + ": " + m.sent.join(", ");
        more.appendChild(sent);
      }
      el.appendChild(more);
    }
    return el;
  }
  function askControls(m) {
    var box = document.createElement("div"); box.className = "assistant-ask";
    if (m.ask.answered) {
      var done = document.createElement("p"); done.className = "muted"; done.textContent = "✓ " + m.ask.answered;
      box.appendChild(done); return box;
    }
    if (m.ask.answer === "choice") {
      m.ask.options.forEach(function (o) {
        var b = document.createElement("button"); b.type = "button"; b.className = "button-small button-secondary";
        b.textContent = o;
        b.addEventListener("click", function () { sendText(o, m.id); });
        box.appendChild(b);
      });
      return box;
    }
    var f = document.createElement("form"); f.className = "assistant-ask-form";
    var field = document.createElement("input");
    field.type = m.ask.answer === "number" ? "number" : "text";
    if (m.ask.answer === "number") { field.step = "any"; field.inputMode = "decimal"; }
    field.setAttribute("aria-label", m.ask.question); field.required = true; field.maxLength = 200;
    var go = document.createElement("button"); go.type = "submit"; go.className = "button-small"; go.textContent = t.answer;
    f.appendChild(field);
    if (m.ask.unit) { var u = document.createElement("span"); u.textContent = " " + m.ask.unit + " "; f.appendChild(u); }
    f.appendChild(go);
    f.addEventListener("submit", function (e) {
      e.preventDefault();
      var v = field.value.trim(); if (v) sendText(v + (m.ask.unit ? " " + m.ask.unit : ""), m.id);
    });
    box.appendChild(f);
    return box;
  }
  function scrollDown() { log.scrollTop = log.scrollHeight; }

  function poll(id) {
    setBusy(true);
    var tries = 0;
    (function again() {
      get(messageUrl(id)).then(function (m) {
        bubble(m); scrollDown();
        if ((m.status === "pending" || m.status === "running") && tries++ < 600) setTimeout(again, 700);
        else { setBusy(false); if (!panel.hidden) post(url("Seen")); else refreshBadge(); }
      }).catch(function () { if (tries++ < 600) setTimeout(again, 2000); else setBusy(false); });
    })();
  }

  function load() {
    if (!ready || !log) return;
    get(url("State")).then(function (s) {
      loaded = true;
      s.messages.forEach(bubble);
      scrollDown();
      s.messages.forEach(function (m) { if (m.status === "pending" || m.status === "running") poll(m.id); });
      if (!panel.hidden) post(url("Seen"));
      setBadge(panel.hidden ? s.unseen : 0);
    });
  }
  function setBadge(n) {
    badges.forEach(function (badge) { badge.hidden = !n; badge.textContent = n ? String(n) : ""; });
  }
  function refreshBadge() {
    get(url("State")).then(function (s) { setBadge(panel.hidden ? s.unseen : 0); });
  }

  /* --- The keyboard ---------------------------------------------------------------------------------
     A tablet's or phone's keyboard does not make the page smaller: the browser moves the page up, and with it the
     head of the window (request, 2026-12-14, iPad). While it is open the window takes exactly what is visible. */
  var view = window.visualViewport;
  function fit() {
    var keyboard = Boolean(view) && !panel.hidden && document.documentElement.clientHeight - view.height > 120;
    root.classList.toggle("is-keyboard", keyboard);
    if (keyboard) {
      root.style.setProperty("--seen-top", view.offsetTop + "px");
      root.style.setProperty("--seen-height", view.height + "px");
    }
  }
  if (view) { view.addEventListener("resize", fit); view.addEventListener("scroll", fit); }

  /* --- Open and close --------------------------------------------------------------------------- */
  function open() {
    panel.hidden = false;
    opener.setAttribute("aria-expanded", "true");
    root.classList.add("is-open");
    document.body.classList.add("assistant-docked");
    fit();
    if (ready && !loaded) load(); else if (ready) { post(url("Seen")); scrollDown(); }
    setBadge(0);
    if (input) input.focus(); else panel.querySelector("a, button").focus();
  }
  function close() {
    panel.hidden = true;
    opener.setAttribute("aria-expanded", "false");
    root.classList.remove("is-open");
    document.body.classList.remove("assistant-docked");
    fit();
    if (opener.offsetParent !== null) opener.focus();
    else { var launch = document.querySelector("[data-assistant-launch]"); if (launch) launch.focus(); }
  }
  opener.addEventListener("click", function () { if (panel.hidden) open(); else close(); });
  root.querySelector("[data-assistant-close]").addEventListener("click", close);
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && !panel.hidden) close();
    /* Ctrl+K (Cmd+K on a Mac): the chat from anywhere, and back (ADR-0186) */
    if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && (e.key === "k" || e.key === "K")) {
      e.preventDefault();
      if (panel.hidden) open(); else close();
    }
  });

  /* --- Photos (request, 2026-12-17: from the camera or the gallery, made smaller here before they leave ------- */
  var pictures = [];  /* {blob, url} waiting to be sent */
  var previews = root.querySelector("[data-assistant-previews]");
  var MOST_PICTURES = 3, SIDE = 1568;
  function shrink(file) {
    return new Promise(function (resolve, reject) {
      var img = new Image(), src = URL.createObjectURL(file);
      img.onload = function () {
        var scale = Math.min(1, SIDE / Math.max(img.naturalWidth, img.naturalHeight));
        var c = document.createElement("canvas");
        c.width = Math.round(img.naturalWidth * scale); c.height = Math.round(img.naturalHeight * scale);
        c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
        URL.revokeObjectURL(src);
        c.toBlob(function (b) { if (b) resolve(b); else reject(); }, "image/jpeg", 0.85);
      };
      img.onerror = function () { URL.revokeObjectURL(src); reject(); };
      img.src = src;
    });
  }
  function showPictures() {
    if (!previews) return;
    previews.textContent = "";
    previews.hidden = !pictures.length;
    pictures.forEach(function (p, i) {
      var box = document.createElement("span"), img = document.createElement("img"), x = document.createElement("button");
      box.className = "assistant-preview"; img.src = p.url; img.alt = t.photo + " " + (i + 1);
      x.type = "button"; x.className = "assistant-preview-remove"; x.textContent = "✕";
      x.setAttribute("aria-label", t.removePhoto + " " + (i + 1));
      x.addEventListener("click", function () { URL.revokeObjectURL(p.url); pictures.splice(i, 1); showPictures(); });
      box.appendChild(img); box.appendChild(x); previews.appendChild(box);
    });
  }
  root.querySelectorAll("[data-assistant-picture]").forEach(function (field) {
    field.addEventListener("change", function () {
      var files = Array.prototype.slice.call(field.files || [], 0, MOST_PICTURES - pictures.length);
      field.value = "";
      files.reduce(function (done, file) {
        return done.then(function () {
          return shrink(file).then(function (blob) {
            pictures.push({ blob: blob, url: URL.createObjectURL(blob) });
          }, function () {
            /* this browser cannot open it (e.g. HEIC): sent as it is, the server reads it or says why not */
            pictures.push({ blob: file, url: URL.createObjectURL(file) });
          });
        });
      }, Promise.resolve()).then(showPictures);
    });
  });

  /* --- Writing ---------------------------------------------------------------------------------- */
  if (form) {
    function grow() { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 160) + "px"; }
    input.addEventListener("input", grow);
    // Enter makes a new line, on every device; only the button sends (request, 2026-12-15. On a desktop the person can
    // choose to send with Enter (request, 2026-12-16; Shift+Enter is then the new line. Kept in this browser only.
    var enter = root.querySelector("[data-assistant-enter]");
    var KEY = "kindly-assistant-enter-sends";
    if (enter) {
      try { enter.checked = localStorage.getItem(KEY) === "1"; } catch (err) { /* private mode: off */ }
      enter.addEventListener("change", function () {
        try { localStorage.setItem(KEY, enter.checked ? "1" : "0"); } catch (err) { /* not kept */ }
      });
    }
    input.addEventListener("keydown", function (e) {
      if (e.key !== "Enter" || e.shiftKey || e.isComposing || !enter || !enter.checked) return;
      if (enter.offsetParent === null) return;  /* hidden on touch screens: there Enter stays a new line */
      e.preventDefault();
      form.requestSubmit();
    });
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      sendText(input.value.trim(), "");
    });
  }
  function sendText(text, replyTo) {
    var withPictures = !replyTo && pictures.length;
    if ((!text && !withPictures) || busy) return;
    var data = page(); data.text = text; data.reply_to = replyTo || "";
    var sent;
    if (withPictures) {  /* the photos as files, the rest as before */
      var body = new FormData();
      Object.keys(data).forEach(function (k) { body.append(k, data[k]); });
      pictures.forEach(function (p, i) { body.append("image", p.blob, "photo" + (i + 1) + ".jpg"); });
      sent = postForm(url("Send"), body);
    } else {
      sent = post(url("Send"), data);
    }
    setBusy(true);
    sent.then(function (j) {
      if (j.error) { setBusy(false); var m = { id: "e" + Date.now(), role: "assistant", status: "error", error: j.error }; bubble(m); scrollDown(); return; }
      if (input && !replyTo) { input.value = ""; input.dispatchEvent(new Event("input")); }
      if (withPictures) { pictures.forEach(function (p) { URL.revokeObjectURL(p.url); }); pictures = []; showPictures(); }
      if (replyTo) get(messageUrl(replyTo)).then(bubble);  /* the question shows its answer now */
      j.messages.forEach(bubble); scrollDown();
      var pending = j.messages.filter(function (m) { return m.status === "pending"; })[0];
      if (pending) poll(pending.id); else setBusy(false);
    }).catch(function () { setBusy(false); });
  }

  /* --- Start ------------------------------------------------------------------------------------ */
  if (ready) {
    refreshBadge();
    if (root.dataset.proactive === "1" && root.dataset.home === "1") {
      post(url("Nudge"), page()).then(function (j) {
        if (!j.started) return;
        (function wait(n) {  /* quiet: it appears only when it is written, with a badge */
          get(messageUrl(j.id)).then(function (m) {
            if (m.status === "pending" || m.status === "running") { if (n < 120) setTimeout(function () { wait(n + 1); }, 2000); }
            else if (m.status === "done" && m.text) { if (loaded) { bubble(m); scrollDown(); } refreshBadge(); }
          }).catch(function () {});
        })(0);
      });
    }
  }

})();
