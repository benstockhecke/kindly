/*
 * The large chart of one value. Plain JavaScript, no library. The app's page
 * of one value renders the markup ([data-chart], [data-range], [data-chart-controls])
 * and calls window.kindlyValueChart(data) (ADR-0162: one code draws until
 * the chart library is ported). The tiles of "My values" are the app's own.
 *
 * Helpers come from chartkit.js. Charts follow the dataviz rules: one series in the accent colour, a
 * 7-day average as the emphasis on the large chart, hairline grid, 2px
 * lines, an end dot with a ring in the surface colour, a crosshair with one
 * tooltip; texts never take the series colour.
 */
(function () {
  "use strict";

  var K = window.kindlyChart;
  var DAY = K.DAY, dateText = K.dateText, el = K.el, parse = K.parse, today = K.today,
      median = K.median, linePath = K.linePath, rolling = K.rolling,
      showTooltip = K.showTooltip, hideTooltip = K.hideTooltip;
  var i18n = K.i18n();

  /* --- One value: the large chart ----------------------------------------------------------- */

  function detail(data) {
    var holder = document.querySelector("[data-chart]");
    var buttons = document.querySelectorAll("[data-range]");
    var all = parse(data.series);
    var state = { range: 365 };

    function draw() {
      buttons.forEach(function (b) { b.setAttribute("aria-pressed", String(+b.dataset.range === state.range)); });
      holder.textContent = "";
      var end = today() + DAY;
      var first = all.length ? all[0].t - DAY : end - 30 * DAY;
      var start = state.range ? Math.max(end - state.range * DAY, first) : first;  // no empty stretch before the first value
      var points = all.filter(function (p) { return p.t >= start; });
      if (!points.length) {
        var none = document.createElement("p");
        none.className = "secondary-link";
        none.textContent = i18n.noValues || "";
        holder.appendChild(none);
        return;
      }
      var w = Math.max(320, holder.clientWidth), h = 280;
      var m = { top: 12, right: 16, bottom: 28, left: 52 };
      var values = points.map(function (p) { return p.v; });
      var low = Math.min.apply(null, values), high = Math.max.apply(null, values);
      if (data.reference) {
        if (data.reference[0] !== null) low = Math.min(low, data.reference[0]);
        if (data.reference[1] !== null) high = Math.max(high, data.reference[1]);
      }
      var spread = (high - low) || Math.abs(high) || 1;
      var never = Math.min.apply(null, values) >= 0;
      low -= spread * 0.08; high += spread * 0.08;
      if (data.scale) { low = data.scale[0]; high = data.scale[1]; }  // a questionnaire item: its whole scale, e.g. 0-3 (DR-15)
      else if (never && low < 0) low = 0;  // never below zero when no value is
      var axis = K.axisRange(low, high, 4, data, K.axisFor(data.code));  // as the person set the axis, if they did
      var ticks = axis.ticks;
      low = axis.low; high = axis.high;
      var x = function (t) { return m.left + (t - start) / (end - start) * (w - m.left - m.right); };
      var y = function (v) { return h - m.bottom - (v - low) / (high - low) * (h - m.top - m.bottom); };
      var lastPoint = points[points.length - 1];
      // the picture in one sentence for screen readers; the table below the chart has every day (ADR-0071)
      var said = (holder.dataset.label || "") + ": " + K.dateText(points[0].t) + " – " + K.dateText(lastPoint.t) + ", " +
        (i18n.latest || "") + " " + K.amount(lastPoint.v, data) + ", " + (i18n.lowest || "") + " " +
        K.amount(Math.min.apply(null, values), data) + ", " + (i18n.highest || "") + " " +
        K.amount(Math.max.apply(null, values), data) + ".";
      var svg = el("svg", { viewBox: "0 0 " + w + " " + h, width: w, height: h, class: "chart-svg", role: "img",
                            "aria-label": said }, holder);

      if (data.reference) {  // the laboratory's reference range as a wash
        var top = data.reference[1] !== null ? data.reference[1] : high, bottom = data.reference[0] !== null ? data.reference[0] : low;
        el("rect", { x: m.left, width: w - m.left - m.right, y: y(top), height: Math.max(0, y(bottom) - y(top)), class: "chart-band" }, svg);
      }
      ticks.forEach(function (v) {
        el("line", { x1: m.left, x2: w - m.right, y1: y(v), y2: y(v), class: "chart-grid" }, svg);
        var label = el("text", { x: m.left - 8, y: y(v) + 4, "text-anchor": "end", class: "chart-axis" }, svg);
        label.textContent = K.tickText(v, data, ticks);
      });
      K.timeAxis(svg, x, start, end, w, h, m);

      var smooth = !data.sparse && points.length >= 14 ? rolling(points, 7) : [];
      var daily = smooth.length ? "chart-line chart-line--context" : "chart-line";
      if (points.length > 1 && !data.sparse) el("path", { d: linePath(points, x, y, 7), class: daily }, svg);
      if (smooth.length > 1) el("path", { d: linePath(smooth, x, y, 7), class: "chart-line chart-line--mean" }, svg);
      if (data.sparse || points.length <= 60) {
        points.forEach(function (p) { el("circle", { cx: x(p.t), cy: y(p.v), r: 4, class: smooth.length ? "chart-dot chart-dot--context" : "chart-dot" }, svg); });
      }
      var last = points[points.length - 1];
      el("circle", { cx: x(last.t), cy: y(last.v), r: 4.5, class: "chart-end" }, svg);

      var cross = el("line", { y1: m.top, y2: h - m.bottom, class: "chart-cross", visibility: "hidden" }, svg);
      var dot = el("circle", { r: 5, class: "chart-end", visibility: "hidden" }, svg);
      var hit = el("rect", { x: m.left, y: m.top, width: w - m.left - m.right, height: h - m.top - m.bottom, class: "chart-hit" }, svg);
      hit.addEventListener("pointermove", function (event) {
        var box = svg.getBoundingClientRect();
        var t = start + ((event.clientX - box.left) * (w / box.width) - m.left) / (w - m.left - m.right) * (end - start);
        var near = points.reduce(function (a, p) { return Math.abs(p.t - t) < Math.abs(a.t - t) ? p : a; });
        cross.setAttribute("x1", x(near.t)); cross.setAttribute("x2", x(near.t)); cross.setAttribute("visibility", "visible");
        dot.setAttribute("cx", x(near.t)); dot.setAttribute("cy", y(near.v)); dot.setAttribute("visibility", "visible");
        var lines = [{ text: K.amount(near.v, data), key: "daily" },
                     { text: dateText(near.t) }];
        var mean = smooth.filter(function (p) { return p.t === near.t; })[0];
        if (mean) lines.splice(1, 0, { text: K.amount(mean.v, data) + " · " + (i18n.mean || ""), key: "mean" });
        showTooltip(lines, event.clientX, event.clientY);
      });
      hit.addEventListener("pointerleave", function () {
        cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); hideTooltip();
      });
    }

    buttons.forEach(function (b) {
      b.addEventListener("click", function () { state.range = +b.dataset.range; draw(); });
    });
    var controls = document.querySelector("[data-chart-controls]");
    controls.hidden = false;
    if (data.code && !data.scale) K.axisControl(controls, [{ code: data.code, name: holder.dataset.label || "", meta: data }], draw);
    var resize;
    window.addEventListener("resize", function () { clearTimeout(resize); resize = setTimeout(draw, 150); });
    draw();
  }

  // called by the app's page of one value once its markup is there (frontend/src/features/values/ValuePage.tsx)
  window.kindlyValueChart = detail;
})();
