/*
 * The start page (ADR-0024): widgets on a grid of 12 columns. This script
 * places them (CSS variables via CSSOM: no inline styles, CSP), lets the
 * person move them by their bar and resize them at the lower right corner
 * in edit mode, snapping to the grid, and draws the charts. Every change
 * of place or size is sent to the server, which checks it and answers with
 * the layout it stored. Widgets never overlap: the others move down, then
 * everything floats up (the same rule as home/widgets.py).
 */
(function () {
  "use strict";

  var K = window.kindlyChart, C = window.kindlyBoardCharts;
  var source = document.getElementById("home-setup");
  if (!source) return;
  var setup = JSON.parse(source.textContent);
  var layout = setup.layout;
  var COLS = setup.columns;
  var grid = document.querySelector("[data-grid]");
  var cellsBox = document.querySelector("[data-cells]");
  var csrf = (document.querySelector("[name=csrfmiddlewaretoken]") || {}).value || "";
  var i18n = K ? K.i18n() : {};
  var narrow = window.matchMedia("(max-width: 50rem)");
  var editing = false;

  function byId(id) { return layout.filter(function (w) { return w.id === id; })[0]; }
  function element(id) { return grid.querySelector('[data-widget="' + id + '"]'); }

  /* --- The grid rule ----------------------------------------------------------------------- */

  function overlaps(a, b) { return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h; }

  function resolve(widgets, first) {
    var order = widgets.slice().sort(function (a, b) {
      if ((a === first) !== (b === first)) return a === first ? -1 : 1;
      return a.y - b.y || a.x - b.x;
    });
    var placed = [];
    order.forEach(function (w) {
      while (placed.some(function (o) { return overlaps(w, o); })) w.y += 1;
      placed.push(w);
    });
    placed.slice().sort(function (a, b) { return a.y - b.y || a.x - b.x; }).forEach(function (w) {
      while (w.y > 0) {
        w.y -= 1;
        if (placed.some(function (o) { return o !== w && overlaps(w, o); })) { w.y += 1; break; }
      }
    });
    return placed;
  }

  function place() {
    var rows = 0;
    layout.forEach(function (w) {
      var el = element(w.id);
      if (!el) return;
      el.style.setProperty("--x", w.x + 1);
      el.style.setProperty("--y", w.y + 1);
      el.style.setProperty("--w", w.w);
      el.style.setProperty("--h", w.h);
      rows = Math.max(rows, w.y + w.h);
    });
    rows += editing ? 2 : 0;
    grid.style.setProperty("--rows", rows);
    if (editing) {
      cellsBox.textContent = "";
      for (var i = 0; i < rows * COLS; i++) cellsBox.appendChild(document.createElement("span"));
    }
  }

  /* --- Saving -------------------------------------------------------------------------------- */

  function save() {
    fetch(setup.save_url, { method: "POST", credentials: "same-origin",
                            headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
                            body: JSON.stringify({ widgets: layout.map(function (w) {
                              return { id: w.id, x: w.x, y: w.y, w: w.w, h: w.h };
                            }) }) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (answer) {
        var sizes = {};
        layout.forEach(function (w) { sizes[w.id] = w.w + "x" + w.h; });
        layout = answer.widgets;
        place();
        layout.forEach(function (w) { if (sizes[w.id] !== w.w + "x" + w.h) draw(w.id); });
      })
      .catch(function () { window.alert(i18n.failed || "Error"); });
  }

  /* --- Moving and resizing -------------------------------------------------------------------- */

  function metrics() {
    var box = grid.getBoundingClientRect();
    var styles = window.getComputedStyle(grid);
    var gap = parseFloat(styles.columnGap) || 12;
    var row = parseFloat(styles.getPropertyValue("--row-height")) || 76;
    return { colW: (box.width - gap * (COLS - 1)) / COLS, gap: gap, row: row };
  }

  function track(event, id, mode) {
    if (!editing || event.button !== 0 || event.target.closest("button")) return;
    event.preventDefault();
    var w = byId(id), start = { x: w.x, y: w.y, w: w.w, h: w.h }, px = event.clientX, py = event.clientY;
    var m = metrics(), size = setup.sizes[w.type];
    var el = element(id);
    el.classList.add(mode === "move" ? "is-moving" : "is-resizing");
    var target = event.currentTarget;
    target.setPointerCapture(event.pointerId);

    function moveTo(e) {
      var dx = Math.round((e.clientX - px) / (m.colW + m.gap)), dy = Math.round((e.clientY - py) / (m.row + m.gap));
      layout.forEach(function (o) { if (o.saved) { o.x = o.saved.x; o.y = o.saved.y; } });  // from the start each time
      if (mode === "move") {
        w.x = Math.max(0, Math.min(COLS - w.w, start.x + dx));
        w.y = Math.max(0, start.y + dy);
      } else {
        w.w = Math.max(size.min[0], Math.min(size.max[0], COLS - w.x, start.w + dx));
        w.h = Math.max(size.min[1], Math.min(size.max[1], start.h + dy));
      }
      layout = resolve(layout, w);
      place();
    }
    layout.forEach(function (o) { o.saved = { x: o.x, y: o.y }; });
    target.addEventListener("pointermove", moveTo);
    target.addEventListener("pointercancel", up);  // the browser took the touch over (a scroll): end cleanly
    target.addEventListener("pointerup", up);
    function up() {
      target.removeEventListener("pointermove", moveTo);
      target.removeEventListener("pointerup", up);
      target.removeEventListener("pointercancel", up);
      el.classList.remove("is-moving", "is-resizing");
      var changed = layout.some(function (o) { return o.x !== o.saved.x || o.y !== o.saved.y; }) ||
        w.w !== start.w || w.h !== start.h;
      layout.forEach(function (o) { delete o.saved; });
      if (changed) save();
      if (mode === "resize") draw(id);
    }
  }

  // No text selection while arranging (iOS starts one on a long press, request, 2026-12-08.
  document.addEventListener("selectstart", function (e) {
    var node = e.target.nodeType === 1 ? e.target : e.target.parentElement;
    if (editing && node && grid.contains(node)) e.preventDefault();
  });

  grid.querySelectorAll("[data-widget]").forEach(function (el) {
    var id = el.dataset.widget;
    el.querySelector("[data-handle]").addEventListener("pointerdown", function (e) { track(e, id, "move"); });
    el.querySelector("[data-resize]").addEventListener("pointerdown", function (e) { track(e, id, "resize"); });
  });

  /* Moving and resizing with buttons, for keyboards and without dragging (B02). */
  function step(id, how) {
    var w = byId(id), size = setup.sizes[w.type];
    var change = {
      up: function () { w.y = Math.max(0, w.y - 1); },
      down: function () { w.y += 1; },
      left: function () { w.x = Math.max(0, w.x - 1); },
      right: function () { w.x = Math.min(COLS - w.w, w.x + 1); },
      wider: function () { w.w = Math.min(size.max[0], COLS - w.x, w.w + 1); },
      narrower: function () { w.w = Math.max(size.min[0], w.w - 1); },
      taller: function () { w.h = Math.min(size.max[1], w.h + 1); },
      shorter: function () { w.h = Math.max(size.min[1], w.h - 1); }
    }[how];
    if (!change) return;
    if (how === "down") {  // past the next widget below, so that the order really changes
      var below = layout.filter(function (o) { return o !== w && o.y >= w.y + w.h && o.x < w.x + w.w && w.x < o.x + o.w; })
        .sort(function (a, b) { return a.y - b.y; })[0];
      w.y = below ? below.y + below.h : w.y + 1;
    } else change();
    layout = resolve(layout, w);
    place();
    save();
    if (how === "wider" || how === "narrower" || how === "taller" || how === "shorter") draw(id);
    var status = document.querySelector("[data-arrange-status]");
    if (status) status.textContent = (setup.i18n_place || "%(name)s: row %(row)s, column %(column)s, %(width)s columns wide")
      .replace("%(name)s", element(id).getAttribute("aria-label")).replace("%(row)s", w.y + 1)
      .replace("%(column)s", w.x + 1).replace("%(width)s", w.w);
    var again = element(id).querySelector('dialog[open] [data-step="' + how + '"]') ||
      element(id).querySelector('[data-step="' + how + '"]');
    if (again) again.focus();
  }

  grid.addEventListener("click", function (event) {
    var arrange = event.target.closest("[data-step]");
    if (arrange) { step(arrange.closest("[data-widget]").dataset.widget, arrange.dataset.step); return; }
    var remove = event.target.closest("[data-remove]");
    if (remove) {
      var id = remove.dataset.remove;
      layout = resolve(layout.filter(function (w) { return w.id !== id; }));
      element(id).remove();
      place();
      save();
      return;
    }
    var settings = event.target.closest("[data-settings]");
    if (settings) document.querySelector('[data-settings-dialog="' + settings.dataset.settings + '"]').showModal();
  });
  document.querySelectorAll("[data-close]").forEach(function (b) {
    b.addEventListener("click", function () { b.closest("dialog").close(); });
  });

  /* --- Edit mode ----------------------------------------------------------------------------- */

  var customize = document.querySelector("[data-customize]");
  var panel = document.querySelector("[data-customize-panel]");
  var addButton = document.querySelector("[data-add-widget]");

  /* "Customize the page" opens one panel: the view, adding a widget, and on
     larger screens moving and resizing; the same button then says "Done". */
  function setEditing(on) {
    var was = editing;
    if (panel) panel.hidden = !on;
    if (customize) {
      customize.setAttribute("aria-expanded", String(!!on));
      customize.textContent = on ? customize.dataset.doneText : customize.dataset.openText;
    }
    editing = on && !narrow.matches && !setup.fixed;
    document.body.classList.toggle("home-editing", editing);
    if (editing && window.getSelection) window.getSelection().removeAllRanges();  // nothing stays marked
    var hint = document.querySelector("[data-edit-hint]"), small = document.querySelector("[data-narrow-hint]");
    if (hint) hint.hidden = narrow.matches;
    if (small) small.hidden = !narrow.matches;
    if (!editing) cellsBox.textContent = "";
    place();
    if (was && !editing) base = layout.map(function (w) { return Object.assign({}, w); });  // as arranged
    if (was !== editing) drawAll();  // the tools of the bar come and go: the charts take the space again
  }
  if (customize) customize.addEventListener("click", function () { setEditing(panel.hidden); });
  if (addButton) addButton.addEventListener("click", function () { document.querySelector("[data-catalog]").showModal(); });

  /* A widget just added: shown and marked for a moment, so the person sees what happened */
  function showAdded(id) {
    var added = id && document.querySelector('[data-widget="' + id + '"]');
    if (!added) return;
    added.classList.add("is-new");
    added.scrollIntoView({ block: "center", behavior: "smooth" });
    setTimeout(function () { added.classList.remove("is-new"); }, 4000);
  }
  narrow.addEventListener("change", function () { setEditing(panel ? !panel.hidden : false); drawAll(); });

  /* --- Contents ------------------------------------------------------------------------------ */

  /* A value widget's curve (request, 2026-12-11: calm, as a trend beside the number. No axis in the card (too busy
     in a small tile); the line under it names the period and the usual range in numbers, the grey band shows where
     it lies, and pointing at the curve names day and value. */
  function spark(holder, d, el) {
    holder.textContent = "";
    var points = d.series.map(function (p) { return { t: Date.parse(p[0] + "T00:00:00Z"), v: p[1] }; });
    if (!points.length) return;
    var w = Math.max(160, holder.clientWidth || el.clientWidth || 240), h = 44;  // as .spark-svg in the CSS
    var m = { left: 4, right: 6, top: 6, bottom: 6 };
    var values = points.map(function (p) { return p.v; });
    if (d.band) values = values.concat([d.band[0], d.band[1]]);
    var low = Math.min.apply(null, values), high = Math.max.apply(null, values);
    if (low === high) { low -= 1; high += 1; }
    var start = points[0].t, end = points[points.length - 1].t;
    if (end === start) { start -= K.DAY; end += K.DAY; }
    var x = function (t) { return m.left + (t - start) / (end - start) * (w - m.left - m.right); };
    var y = function (v) { return h - m.bottom - (v - low) / (high - low) * (h - m.top - m.bottom); };
    var svg = K.el("svg", { viewBox: "0 0 " + w + " " + h, preserveAspectRatio: "none", class: "spark-svg" }, holder);
    if (d.band) {  // the usual range (analysis.assess), the same as the words say
      var top = y(Math.min(high, d.band[1])), bottom = y(Math.max(low, d.band[0]));
      if (bottom > top) K.el("rect", { x: m.left, y: top, width: w - m.left - m.right, height: bottom - top, class: "spark-band" }, svg);
    }
    var drawn = points.length > 40 ? K.rolling(points, 7) : points;
    if (drawn.length >= 5) K.el("path", { d: K.linePath(drawn, x, y, 7), class: "spark-line" }, svg);
    else points.forEach(function (p) { K.el("circle", { cx: x(p.t), cy: y(p.v), r: 3, class: "spark-dot" }, svg); });  // DR-15
    var last = points[points.length - 1];
    K.el("circle", { cx: x(last.t), cy: y(last.v), r: 4, class: "spark-end" }, svg);
    holder.setAttribute("data-drawn-width", String(w));
    // the crosshair: the nearest day, its value; the card's link stays the click target
    var cross = K.el("line", { x1: 0, x2: 0, y1: m.top, y2: h - m.bottom, class: "spark-cross", visibility: "hidden" }, svg);
    var mark = K.el("circle", { cx: 0, cy: 0, r: 4, class: "spark-end", visibility: "hidden" }, svg);
    svg.addEventListener("pointermove", function (event) {
      var box = svg.getBoundingClientRect(), px = (event.clientX - box.left) / box.width * w;
      var t = start + (px - m.left) / (w - m.left - m.right) * (end - start), best = points[0];
      points.forEach(function (p) { if (Math.abs(p.t - t) < Math.abs(best.t - t)) best = p; });
      cross.setAttribute("x1", x(best.t)); cross.setAttribute("x2", x(best.t)); cross.setAttribute("visibility", "visible");
      mark.setAttribute("cx", x(best.t)); mark.setAttribute("cy", y(best.v)); mark.setAttribute("visibility", "visible");
      K.showTooltip([{ text: K.amount(best.v, d) }, { text: K.dateText(best.t) }], event.clientX, event.clientY);
    });
    svg.addEventListener("pointerleave", function () {
      cross.setAttribute("visibility", "hidden"); mark.setAttribute("visibility", "hidden"); K.hideTooltip();
    });
  }

  function draw(id) {
    var d = setup.data[id], el = element(id);
    if (!d || !el || !K || !C) return;
    var holder = el.querySelector('[data-spark="' + id + '"], [data-chart="' + id + '"]');
    if (!holder) return;
    holder.textContent = "";
    if (d.series) { spark(holder, d, el); return; }
    // The height comes from the widget's size in the grid, as while arranging, never from the space the chart
    // took last time: where rows grow with their content (below 64rem), that grew with every redraw, and iOS
    // redraws on every scroll (its address bar changes the window's height).
    var height = narrow.matches ? 260 : Math.max(80, gridHeight(id) - (el.getBoundingClientRect().height
                                                                        - holder.getBoundingClientRect().height));
    C.draw(holder, d.chart, d.periods, { height: height, noTable: true });
    // Notes and legends under the chart take as many lines as the width needs: shrink the chart until they fit
    var over = holder.scrollHeight - holder.clientHeight;
    if (!narrow.matches && over > 0) {
      holder.textContent = "";
      C.draw(holder, d.chart, d.periods, { height: Math.max(80, height - over - 4), noTable: true });
    }
  }

  function gridHeight(id) {
    var w = layout.filter(function (x) { return x.id === id; })[0], m = metrics();
    return w ? w.h * m.row + (w.h - 1) * m.gap : 0;
  }

  /* A widget whose content does not fit grows by the rows it needs, never cuts (request, 2026-12-08: inputs and
     sliders were cut off since the larger reading text). The arranged layout stays the base: each pass starts
     from it, and the widgets below move down. Not while arranging: there the sizes are the person's. */
  var base = layout.map(function (w) { return Object.assign({}, w); });
  function growToFit(again) {
    if (narrow.matches || editing) return;
    if (!again) {
      layout = base.map(function (w) { return Object.assign({}, w); });
      place();
    }
    var m = metrics(), grown = [];
    layout.forEach(function (w) {
      var el = element(w.id), body = el && el.querySelector(".widget-body");
      if (!body) return;
      body.style.removeProperty("--fit");
      body.classList.remove("is-scrolling");
      body.removeAttribute("tabindex");
      var extra = body.scrollHeight - body.clientHeight;
      if (extra > 1) {
        w.h += Math.ceil(extra / (m.row + m.gap));
        grown.push(w);
      }
    });
    grown.forEach(function (w) { layout = resolve(layout, w); });
    if (grown.length) place();
  }

  function drawAll() {
    Object.keys(setup.data).forEach(draw);  // first drawn, so the small charts count when measuring
    var before = {};
    layout.forEach(function (w) { before[w.id] = w.h; });
    for (var pass = 0; pass < 3; pass++) {  // a chart drawn for its new size can ask for a little more
      growToFit(pass > 0);
      var changed = layout.filter(function (w) { return before[w.id] !== w.h; });
      if (!changed.length) break;
      changed.forEach(function (w) { before[w.id] = w.h; draw(w.id); });
    }
    fitAll();
  }

  /* Content that does not fit its widget is scaled down step by step (to 70 %), never cut and never
     scrolled (request, 2026-12-07; each kind's smallest size keeps it readable. Phones: widgets grow instead. */
  /* Content scales down to fit, but never below 85 % (about 13 px), and not at all when the person set a
     larger font in the browser: what then does not fit can be scrolled, by keyboard too (B04; WCAG 1.4.4,
     1.4.12). */
  var SMALLEST = 0.85;
  function fit(body) {
    body.style.removeProperty("--fit");
    body.classList.remove("is-scrolling");
    body.removeAttribute("tabindex");
    if (narrow.matches) return;
    var own = parseFloat(window.getComputedStyle(document.documentElement).fontSize) > 16;
    for (var f = 1; !own && body.scrollHeight > body.clientHeight + 1 && f > SMALLEST; ) {
      f = Math.round((f - 0.05) * 100) / 100;
      body.style.setProperty("--fit", f);
    }
    if (body.scrollHeight > body.clientHeight + 1) {
      body.classList.add("is-scrolling");
      body.setAttribute("tabindex", "0");
    }
  }
  function fitAll() { document.querySelectorAll(".widget > .widget-body").forEach(fit); }

  // A widget whose width changes after the first drawing (fonts, the grid settling, a view transition) is drawn
  // again for its new width, so the small curves always fill their box
  if (window.ResizeObserver) {
    var watched = new ResizeObserver(function (entries) {
      entries.forEach(function (entry) {
        var holder = entry.target, drawn = Number(holder.getAttribute("data-drawn-width") || 0);
        if (holder.clientWidth && Math.abs(holder.clientWidth - drawn) > 8) {
          var id = holder.getAttribute("data-spark");
          if (id) draw(id);
        }
      });
    });
    document.querySelectorAll("[data-spark]").forEach(function (holder) { watched.observe(holder); });
  }
  var resize;
  var lastWidth = window.innerWidth;
  window.addEventListener("resize", function () {
    if (window.innerWidth === lastWidth) return;  // only the height: the address bar on a phone or tablet
    lastWidth = window.innerWidth;
    clearTimeout(resize); resize = setTimeout(drawAll, 150);
  });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { growToFit(); fitAll(); });
  var params = new URLSearchParams(window.location.search);
  setEditing(params.get("edit") === "1");
  if (params.has("edit")) window.history.replaceState(null, "", window.location.pathname);
  showAdded(params.get("added"));
  drawAll();

  /* Where to find what: once, until the person closes it (ADR-0071). The server leaves it out once a cookie says
     it was closed, so it never appears after the first paint and pushes the widgets down (DR-02). */
  var intro = document.querySelector("[data-nav-intro]");
  if (intro) {
    var remember = function () { document.cookie = "kindly_nav_intro=1; path=/; max-age=31536000; SameSite=Lax; Secure"; };
    var seen = false;
    try { seen = window.localStorage.getItem("kindly-nav-intro") === "1"; } catch (e) { seen = false; }
    if (seen) { remember(); intro.hidden = true; }  // closed before the cookie existed
    intro.querySelector("[data-nav-intro-close]").addEventListener("click", function () { intro.hidden = true; remember(); });
  }
})();

/* What's new below the widgets (DR-02): closed, it stays away until the next version. */
(function () {
  "use strict";
  var row = document.querySelector("[data-news-note]");
  if (!row) return;
  var KEY = "kindly-news-closed", version = row.dataset.newsNote;
  try { if (localStorage.getItem(KEY) === version) { row.hidden = true; return; } } catch (e) { /* private mode */ }
  row.querySelector("[data-news-close]").addEventListener("click", function () {
    try { localStorage.setItem(KEY, version); } catch (e) { /* private mode */ }
    row.hidden = true;
  });
})();
