/*
 * The charts of the analysis workspace (ADR-0021): over time, X against Y,
 * table, and their CSV. Shared by a tab (board.js) and the free exploring
 * (explore.js). They draw what the server computed (analysis/boards.py).
 */
(function () {
  "use strict";

  var K = window.kindlyChart;
  if (!K) return;
  var i18n = K.i18n();
  var DAY = K.DAY, el = K.el, number = K.number;

  function node(tag, attrs, text) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "className") n.className = attrs[k]; else n.setAttribute(k, attrs[k]);
    });
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }

  // How a value reads (chartkit): times of day as "6:40", durations as "7 h 30 min" (request, 2026-12-08
  function shown(v, meta, decimals) { return K.bare(v, meta, decimals); }
  function unitText(v, meta) { return K.amount(v, meta); }
  function unitLabel(meta) { var u = K.unitAfter(meta); return u ? " (" + u + ")" : ""; }
  function change(v, meta, decimals) {  // a slope or its range: signed, durations in minutes and hours
    return meta.clock || meta.duration ? K.amount(v, meta, decimals, true) : (v > 0 ? "+" : "") + number(v, decimals);
  }
  // the axis the person set for a value is kept by its code (a transformed value has its own scale)
  function axisKey(meta) {
    return meta.code + (meta.transform && meta.transform !== "none" && meta.transform !== "avg" ? "|" + meta.transform : "");
  }
  function toTime(iso) { return Date.parse(iso + "T00:00:00Z"); }
  function isoDay(t) { return new Date(Math.round(t / DAY) * DAY).toISOString().slice(0, 10); }

  function format(text, n) { return (text || "").replace("%(n)s", n); }

  /* --- Over time ---------------------------------------------------------------------------- */

  function trendSentence(s) {
    var t = s.trend.info, meta = s.meta, digits = meta.decimals + 1;
    var text = t.words + ": " + change(t.slope, meta, digits) + (K.unitAfter(meta) ? " " + meta.unit : "") + " " + i18n.per30;
    text += " (" + i18n.range95 + " " + change(t.low, meta, digits) + " … " + change(t.high, meta, digits) + "; p " +
      (t.p < 0.001 ? "< " + number(0.001, 3) : "= " + number(t.p, t.p < 0.01 ? 3 : 2)) + (t.weekly ? "; " + i18n.weeklyMeans : "") + ")";
    return text;
  }

  function sample(kind, slot) {  // a short stroke of a layer for the legend, in the line's colour when there is one line
    var svg = el("svg", { viewBox: "0 0 28 10", width: 28, height: 10, class: "layer-sample" + (slot ? " layer-sample--" + slot : ""), "aria-hidden": "true" });
    el(kind === "trend" ? "line" : "path", kind === "trend" ? { x1: 2, x2: 26, y1: 8, y2: 2, class: "layer-trend" }
      : { d: kind === "raw" ? "M2,7L8,3L14,8L20,2L26,6" : "M2,7C9,7 12,3 26,3", class: kind }, svg);
    return svg;
  }

  // the colour key and its name in one item: a wrapping legend never leaves the key at the end of the line above
  function keyItem(slot, text) {
    var item = node("span", { className: "layer-item" });
    item.appendChild(node("span", { className: "series-key series-key--" + slot, "aria-hidden": "true" }));
    item.appendChild(document.createTextNode(text));
    return item;
  }

  function layerLegend(holder, d, series, periods, opts) {
    var compact = Boolean(opts.height) && !opts.stats;
    var legend = node("p", { className: "board-legend layer-legend" });
    var one = series.length === 1 ? series[0].slot : null;
    var item = function (kind, text) {
      var span = node("span", { className: "layer-item" });
      span.appendChild(sample(kind, one));
      span.appendChild(document.createTextNode(text));
      legend.appendChild(span);
    };
    item("raw", d.res === "day" ? i18n.dailyValues : (d.res === "week" ? i18n.weeklyValues : i18n.monthlyValues));
    (d.ma || []).forEach(function (w, k) { item("layer-ma layer-ma--" + (k + 1), format(i18n.maLong, w)); });
    if (d.curve) item("layer-curve", i18n.curve);
    if (d.curve) item("layer-curve layer-curve--edge", i18n.curveEdge);
    if (d.trend) item("trend", i18n.trendLine);
    holder.appendChild(legend);
    if (!d.trend || compact || opts.noStats) return;  // in a widget: the verdict on the line's tooltip only
    var stats = node("ul", { className: "scatter-stats" });
    series.forEach(function (s) {
      if (!s.s.trend && s.s.trend !== null) return;
      var li = node("li");
      li.appendChild(node("span", { className: "series-key series-key--" + s.slot, "aria-hidden": "true" }));
      var who = periods.length > 1 ? periods[s.s.period].label + (d.values.length > 1 ? " · " + s.meta.name : "") : s.meta.name;
      li.appendChild(document.createTextNode(who + ": " + (s.trend ? trendSentence(s) : i18n.trendFew)));
      stats.appendChild(li);
    });
    holder.appendChild(stats);
    if (!opts.quiet) holder.appendChild(node("p", { className: "board-note" }, i18n.trendHint));
  }

  /* --- One day across all charts of a page ---------------------------------------------------------
     Hovering a day in one chart over time shows the same day in the others;
     a click holds it there (a pin with the date) until another click on it or
     Escape. Charts that are redrawn or removed drop out by themselves. */

  var sync = {
    charts: [], locked: null,
    add: function (chart) {
      this.charts = this.charts.filter(function (c) { return c.svg.isConnected; });
      this.charts.push(chart);
      if (this.locked !== null) chart.show(this.locked, true);
      return chart;
    },
    each: function (f) { this.charts.forEach(function (c) { if (c.svg.isConnected) f(c); }); },
    show: function (from, t) { var self = this; this.each(function (c) { if (c !== from) c.show(t, self.locked === t); }); },
    leave: function () { var t = this.locked; this.each(function (c) { if (t === null) c.hide(); else c.show(t, true); }); },
    lock: function (t) {
      this.locked = this.locked === t ? null : t;
      var locked = this.locked;
      this.each(function (c) { if (locked === null) c.hide(); else c.show(locked, true); });
    }
  };
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && sync.locked !== null) sync.lock(sync.locked);
  });

  function drawLine(holder, d, periods, opts) {
    opts = opts || {};
    var step = d.res === "month" ? 30 : (d.res === "week" ? 7 : 1);  // days per point
    var many = periods.length > 1;
    var common = d.scale === "common";
    var layered = Boolean((d.ma && d.ma.length) || d.trend || d.curve);
    var starts = periods.map(function (p) { return toTime(p.start); });
    var series = d.series.map(function (s) {
      var points = s.points.map(function (p) { return { t: toTime(p[0]), v: p[1] }; });
      var mean = 0, sd = 1;
      if (common && points.length) {
        mean = points.reduce(function (a, p) { return a + p.v; }, 0) / points.length;
        sd = Math.sqrt(points.reduce(function (a, p) { return a + (p.v - mean) * (p.v - mean); }, 0) / Math.max(1, points.length - 1)) || 1;
      }
      var toPoints = function (list) { return (list || []).map(function (p) { return { t: toTime(p[0]), v: p[1] }; }); };
      var ma = (s.ma || []).map(function (m) {
        var lookup = {};
        var pts = toPoints(m.points);
        pts.forEach(function (p) { lookup[p.t] = p.v; });
        return { w: m.w, points: pts, at: lookup };
      });
      var trend = s.trend ? { from: toTime(s.trend.start), to: toTime(s.trend.end), info: s.trend } : null;
      var curve = toPoints(s.curve), curveAt = {};
      curve.forEach(function (p) { curveAt[p.t] = p.v; });
      return { s: s, meta: d.values[s.value], points: points, mean: mean, sd: sd, ma: ma, curve: curve, curveAt: curveAt, trend: trend,
               slot: (many ? s.period : s.value) + 1,
               pos: function (t) { return many ? (t - starts[s.period]) / DAY : t; } };
    });
    if (!series.some(function (s) { return s.points.length; })) {
      holder.appendChild(node("p", { className: "note" }, i18n.noValues));
      return;
    }
    var panels = common ? [series] : d.values.map(function (_v, i) { return series.filter(function (s) { return s.s.value === i; }); });
    var maxDays = Math.max.apply(null, periods.map(function (p) { return p.days; }));
    var start = many ? 0 : starts[0], end = many ? maxDays : toTime(periods[0].end) + DAY;
    if (!many) {  // no empty stretch before the first value
      var firsts = series.filter(function (x) { return x.points.length; }).map(function (x) { return x.points[0].t; });
      start = Math.max(start, Math.min.apply(null, firsts) - DAY);
    }
    var w = Math.max(280, holder.clientWidth);
    var m = { top: 18, right: 12, bottom: 26, left: common ? 74 : 52 };
    var panelH = common ? (opts.big ? 400 : 220) : (panels.length > 1 ? (opts.big ? Math.max(170, 520 / panels.length) : 120) : (opts.big ? 400 : 190)), gap = 30;
    if (opts.height && layered) opts = Object.assign({}, opts, { height: opts.height - 26 });  // room for the legend
    if (opts.height) panelH = Math.max(50, (opts.height - m.top - m.bottom - (panels.length - 1) * gap - (common ? 24 : 0)) / panels.length);
    var h = m.top + panels.length * panelH + (panels.length - 1) * gap + m.bottom;
    var x = function (v) { return m.left + (v - start) / (end - start) * (w - m.left - m.right); };
    var svg = el("svg", { viewBox: "0 0 " + w + " " + h, width: w, height: h, class: "chart-svg", role: "img",
                          "aria-label": d.values.map(function (v) { return v.label; }).join(", ") }, holder);
    var scales = [];
    panels.forEach(function (group, i) {
      var top = m.top + i * (panelH + gap);
      var value = function (s, v) { return common ? (v - s.mean) / s.sd : v; };
      var all = [];
      group.forEach(function (s) {
        s.points.forEach(function (p) { all.push(value(s, p.v)); });
        if (s.trend) all.push(value(s, s.trend.info.from), value(s, s.trend.info.to));
      });
      if (!all.length) all = [0, 1];
      var low = Math.min.apply(null, all), high = Math.max.apply(null, all);
      if (common) { low = Math.min(low, -1); high = Math.max(high, 1); }
      var bars = d.mark === "bars" && group.length === 1;
      // bars stand on zero: it belongs to the axis on both sides (request, 2026-12-14: an energy balance with only
      // negative days hung above the panel and over its name); air only on the side the bars point to
      if (bars) { low = Math.min(0, low); high = Math.max(0, high); }
      var spread = (high - low) || Math.abs(high) || 1;
      if (!bars || low < 0) low -= spread * 0.06;
      if (!bars || high > 0) high += spread * 0.06;
      var own = common ? null : group[0].meta;  // one value's axis: its own units, as the person set it
      var axis = K.axisRange(low, high, panels.length > 1 ? 3 : 4, own, own ? K.axisFor(axisKey(own)) : {});
      var ticks = axis.ticks;
      low = axis.low; high = axis.high;
      var y = function (v) { return top + panelH - (v - low) / (high - low) * panelH; };
      scales.push({ group: group, y: y, value: value });
      ticks.forEach(function (v) {
        el("line", { x1: m.left, x2: w - m.right, y1: y(v), y2: y(v), class: v === 0 && common ? "chart-baseline" : "chart-grid" }, svg);
        var label = el("text", { x: m.left - 6, y: y(v) + 4, "text-anchor": "end", class: "chart-axis" }, svg);
        label.textContent = common ? (v === 0 ? (i18n.average || "0") : (v > 0 ? "+" : "") + number(v, K.tickDecimals(ticks))) :
          K.tickText(v, own, ticks);
      });
      if (!common) {
        var meta = group[0].meta;
        var name = el("text", { x: m.left, y: top - 6, class: "chart-panel-label" }, svg);
        name.textContent = meta.label + unitLabel(meta);
        if (!many && d.values.length > 1) {
          el("line", { x1: m.left - 26, x2: m.left - 10, y1: top - 10, y2: top - 10, class: "cmp-line cmp--" + group[0].slot }, svg);
        }
      }
      group.forEach(function (s) {
        var pts = s.points.map(function (p) { return { t: s.pos(p.t), v: value(s, p.v) }; });
        var slot = " cmp--" + s.slot + (layered ? " is-faint" : "");
        if (bars) {
          var bw = Math.max(1, (w - m.left - m.right) / ((end - start) / ((many ? 1 : DAY) * step)) * 0.7);
          // inside the panel also when the person set an axis that leaves zero or a value out
          var inPanel = function (py) { return Math.max(top, Math.min(top + panelH, py)); };
          var zero = inPanel(y(0));
          if (low < 0 && high > 0) el("line", { x1: m.left, x2: w - m.right, y1: zero, y2: zero, class: "chart-baseline" }, svg);
          pts.forEach(function (p) {
            var cx = x(p.t + (many ? 0.5 : DAY / 2) * step), py = inPanel(y(p.v));
            el("rect", { x: cx - bw / 2, y: Math.min(py, zero), width: bw, height: Math.abs(zero - py), rx: Math.min(2, bw / 2), class: "cmp-bar cmp-fill--" + s.slot }, svg);
          });
        } else if (d.mark === "points") {
          pts.forEach(function (p) { el("circle", { cx: x(p.t), cy: y(p.v), r: 2.75, class: "cmp-dot" + slot }, svg); });
        } else {
          var gapDays = 7 * step * (many ? 1 : DAY) + (step > 1 ? step * (many ? 1 : DAY) : 0);
          var path = "";
          pts.forEach(function (p, k) {
            var jump = k === 0 || p.t - pts[k - 1].t > gapDays;
            path += (jump ? "M" : "L") + x(p.t).toFixed(1) + "," + y(p.v).toFixed(1);
          });
          if (pts.length > 1) el("path", { d: path, class: "cmp-line" + slot }, svg);
          if (pts.length <= 2 || (step > 1 && pts.length <= 60)) pts.forEach(function (p) { el("circle", { cx: x(p.t), cy: y(p.v), r: 3, class: "cmp-dot" + slot }, svg); });
        }
      });
      // the layers over the values: smooth curve, moving averages, trend line (thin to bold, never a second axis)
      var day = many ? 1 : DAY;
      var linePath = function (list) {
        var path = "";
        list.forEach(function (p, k) {
          var t = s0pos(p);
          path += (k === 0 || t - s0pos(list[k - 1]) > 7 * day ? "M" : "L") + x(t).toFixed(1) + "," + y(p.v).toFixed(1);
        });
        return path;
      };
      var s0pos;
      group.forEach(function (s) {
        s0pos = function (p) { return s.pos(p.t); };
        var scaled = function (list) { return list.map(function (p) { return { t: p.t, v: value(s, p.v) }; }); };
        if (s.curve.length > 1) {  // the last tenth of the smoothing has data on one side only: dashed, less sure
          var cut = Math.max(1, Math.floor(s.curve.length * 0.9));
          el("path", { d: linePath(scaled(s.curve.slice(0, cut + 1))), class: "layer-curve cmp--" + s.slot }, svg);
          el("path", { d: linePath(scaled(s.curve.slice(cut))), class: "layer-curve layer-curve--edge cmp--" + s.slot }, svg);
        }
        s.ma.forEach(function (m, k) {
          if (m.points.length > 1) el("path", { d: linePath(scaled(m.points)), class: "layer-ma layer-ma--" + (k + 1) + " cmp--" + s.slot }, svg);
        });
        if (s.trend) {
          var t0 = s.pos(s.trend.from), t1 = s.pos(s.trend.to);
          var line = el("line", { x1: x(t0), y1: y(value(s, s.trend.info.from)), x2: x(t1), y2: y(value(s, s.trend.info.to)),
                                  class: "layer-trend cmp--" + s.slot + (s.trend.info.direction === "none" ? " layer-trend--none" : "") }, svg);
          el("title", {}, line).textContent = trendSentence(s);
        }
      });
    });
    if (many) {
      var dayTicks = K.niceTicks(0, maxDays, Math.max(3, Math.floor(w / 110)));
      dayTicks.forEach(function (v) {
        var t = el("text", { x: x(v), y: h - 8, "text-anchor": "middle", class: "chart-axis" }, svg);
        t.textContent = (v === 0 ? (i18n.day || "") + " " : "") + number(v, 0);
      });
      el("line", { x1: m.left, x2: w - m.right, y1: h - m.bottom, y2: h - m.bottom, class: "chart-baseline" }, svg);
    } else {
      K.timeAxis(svg, x, start, end, w, h, m);
    }
    if (common) holder.appendChild(node("p", { className: "board-note" }, i18n.commonHint));
    if (layered) layerLegend(holder, d, series, periods, opts);
    if (!many && common && d.values.length > 1) {
      var legend = node("p", { className: "board-legend" });
      d.values.forEach(function (v, i) { legend.appendChild(keyItem(i + 1, v.label)); });
      holder.insertBefore(legend, holder.firstChild);
    }

    var cross = el("line", { y1: m.top, y2: h - m.bottom, class: "chart-cross", visibility: "hidden" }, svg);
    var pin = el("text", { y: m.top - 4, "text-anchor": "middle", class: "chart-pin", visibility: "hidden" }, svg);
    var markers = series.map(function (s) { return el("circle", { r: 4.5, class: "cmp-marker cmp--" + s.slot, visibility: "hidden" }, svg); });
    var hit = el("rect", { x: m.left, y: m.top - 14, width: w - m.left - m.right, height: h - m.top - m.bottom + 14, class: "chart-hit" }, svg);
    function snap(at) {
      at = many ? Math.round(at) : Math.round(at / DAY) * DAY;
      if (step > 1) {  // weeks or months: the nearest point
        var near = null;
        series.forEach(function (sr) { sr.points.forEach(function (p) { var v = sr.pos(p.t); if (near === null || Math.abs(v - at) < Math.abs(near - at)) near = v; }); });
        if (near !== null) at = near;
      }
      return at;
    }
    // the cross and the markers at ``at``; the lines for the tooltip
    function mark(at, locked) {
      cross.setAttribute("x1", x(at)); cross.setAttribute("x2", x(at)); cross.setAttribute("visibility", "visible");
      cross.classList.toggle("chart-cross--locked", Boolean(locked));
      if (locked) { pin.setAttribute("x", x(at)); pin.textContent = K.dateText(at); pin.setAttribute("visibility", "visible"); }
      else pin.setAttribute("visibility", "hidden");
      var lines = many ? [] : [{ text: K.dateText(at), className: "tt-label" }];
      if (many) lines.push({ text: (i18n.day || "") + " " + number(at, 0), className: "tt-label" });
      scales.forEach(function (scale) {
        scale.group.forEach(function (s) {
          var marker = markers[series.indexOf(s)];
          var hitPoint = null;
          for (var k = 0; k < s.points.length; k++) { if (s.pos(s.points[k].t) === at) { hitPoint = s.points[k]; break; } }
          if (!hitPoint) { marker.setAttribute("visibility", "hidden"); return; }
          marker.setAttribute("cx", x(at)); marker.setAttribute("cy", scale.y(scale.value(s, hitPoint.v)));
          marker.setAttribute("visibility", "visible");
          var who = many ? periods[s.s.period].label + (d.values.length > 1 ? " · " + s.meta.name : "") + " · " + K.dateText(hitPoint.t) : s.meta.name;
          lines.push({ text: who + ": " + unitText(hitPoint.v, s.meta), key: "cmp-" + s.slot, className: "tt-value" });
          s.ma.forEach(function (m) {
            var v = m.at[hitPoint.t];
            if (v !== undefined) lines.push({ text: "  " + format(i18n.maShort, m.w) + ": " + unitText(v, s.meta), className: "tt-sub" });
          });
          var smooth = s.curveAt[hitPoint.t];  // the smoothed value of the same day too, not only the day's
          if (smooth !== undefined) lines.push({ text: "  " + i18n.curve + ": " + unitText(smooth, s.meta), className: "tt-sub" });
        });
      });
      return lines;
    }
    function unmark() {
      cross.setAttribute("visibility", "hidden"); pin.setAttribute("visibility", "hidden");
      markers.forEach(function (mk) { mk.setAttribute("visibility", "hidden"); });
    }
    // the same day in every chart over time on the page (not for compared periods: their days differ)
    var me = many ? null : sync.add({ svg: svg, hide: unmark, show: function (t, locked) {
      if (t < start || t > end) { unmark(); return; }
      mark(snap(t), locked);
    } });
    var downX = null;
    hit.addEventListener("pointermove", function (event) {
      var box = svg.getBoundingClientRect();
      var at = snap(start + ((event.clientX - box.left) * (w / box.width) - m.left) / (w - m.left - m.right) * (end - start));
      if (drag) {
        var a = Math.min(drag.x0, x(at)), b = Math.max(drag.x0, x(at));
        band.setAttribute("x", a); band.setAttribute("width", b - a); band.setAttribute("visibility", "visible");
      }
      K.showTooltip(mark(at, sync.locked === at), event.clientX, event.clientY);
      if (me) sync.show(me, at);
    });
    hit.addEventListener("pointerleave", function () {
      K.hideTooltip();
      if (me) sync.leave(); else unmark();
    });
    if (me) {  // a click holds the day in all charts; another click on it, or Escape, lets go
      hit.addEventListener("pointerdown", function (event) { downX = event.clientX; });
      hit.addEventListener("click", function (event) {
        if (downX === null || Math.abs(event.clientX - downX) > 4) return;
        var box = svg.getBoundingClientRect();
        sync.lock(snap(start + ((event.clientX - box.left) * (w / box.width) - m.left) / (w - m.left - m.right) * (end - start)));
      });
    }
    // zoom: drag across the chart to see that stretch in detail
    var drag = null;
    var band = el("rect", { y: m.top - 14, height: h - m.top - m.bottom + 14, class: "zoom-band", visibility: "hidden" }, svg);
    svg.insertBefore(band, hit);
    if (opts.onZoom && !many) {
      hit.classList.add("chart-hit--zoom");
      var timeAt = function (event) {
        var box = svg.getBoundingClientRect();
        return start + ((event.clientX - box.left) * (w / box.width) - m.left) / (w - m.left - m.right) * (end - start);
      };
      hit.addEventListener("pointerdown", function (event) {
        drag = { t0: timeAt(event), x0: (event.clientX - svg.getBoundingClientRect().left) * (w / svg.getBoundingClientRect().width) };
        hit.setPointerCapture(event.pointerId);
      });
      hit.addEventListener("pointerup", function (event) {
        if (!drag) return;
        var t1 = timeAt(event), t0 = drag.t0;
        drag = null;
        band.setAttribute("visibility", "hidden");
        if (Math.abs(t1 - t0) < 3 * DAY) return;
        opts.onZoom(isoDay(Math.min(t0, t1)), isoDay(Math.max(t0, t1)));
      });
    }
    if (opts.onWheel && !many) {  // zoom out: double-click; in and out: Ctrl/⌘ + wheel (the page keeps scrolling otherwise)
      var timeAtEvent = function (event) {
        var box = svg.getBoundingClientRect();
        return start + ((event.clientX - box.left) * (w / box.width) - m.left) / (w - m.left - m.right) * (end - start);
      };
      hit.addEventListener("dblclick", function (event) { opts.onWheel(isoDay(timeAtEvent(event)), true); });
      hit.addEventListener("wheel", function (event) {
        if (!event.ctrlKey && !event.metaKey) return;
        event.preventDefault();
        opts.onWheel(isoDay(timeAtEvent(event)), event.deltaY > 0);
      }, { passive: false });
    }
  }

  /* --- X against Y -------------------------------------------------------------------------- */

  function drawScatter(holder, d, periods, opts) {
    opts = opts || {};
    var all = [];
    d.periods.forEach(function (p, j) { p.points.forEach(function (q) { all.push({ x: q[0], y: q[1], day: q[2], period: j }); }); });
    if (!all.length) { holder.appendChild(node("p", { className: "note" }, i18n.noValues)); return; }
    var w = Math.max(240, holder.clientWidth), h = opts.height ? Math.max(160, opts.height - 70) : (opts.big ? 440 : 250);
    var m = { top: 10, right: 12, bottom: 42, left: 58 };
    function domain(values, meta) {
      var low = Math.min.apply(null, values), high = Math.max.apply(null, values);
      var spread = (high - low) || Math.abs(high) || 1;
      return K.axisRange(low - spread * 0.05, high + spread * 0.05, 4, meta, K.axisFor(axisKey(meta)));
    }
    var dx = domain(all.map(function (p) { return p.x; }), d.x), dy = domain(all.map(function (p) { return p.y; }), d.y);
    var x = function (v) { return m.left + (v - dx.low) / (dx.high - dx.low) * (w - m.left - m.right); };
    var y = function (v) { return h - m.bottom - (v - dy.low) / (dy.high - dy.low) * (h - m.top - m.bottom); };
    var svg = el("svg", { viewBox: "0 0 " + w + " " + h, width: w, height: h, class: "chart-svg", role: "img",
                          "aria-label": d.y.label + " – " + d.x.label }, holder);
    dy.ticks.forEach(function (v) {
      el("line", { x1: m.left, x2: w - m.right, y1: y(v), y2: y(v), class: "chart-grid" }, svg);
      el("text", { x: m.left - 6, y: y(v) + 4, "text-anchor": "end", class: "chart-axis" }, svg).textContent = K.tickText(v, d.y, dy.ticks);
    });
    dx.ticks.forEach(function (v) {
      el("line", { x1: x(v), x2: x(v), y1: m.top, y2: h - m.bottom, class: "chart-grid" }, svg);
      el("text", { x: x(v), y: h - m.bottom + 15, "text-anchor": "middle", class: "chart-axis" }, svg).textContent = K.tickText(v, d.x, dx.ticks);
    });
    el("line", { x1: m.left, x2: w - m.right, y1: h - m.bottom, y2: h - m.bottom, class: "chart-baseline" }, svg);
    el("text", { x: (m.left + w - m.right) / 2, y: h - 6, "text-anchor": "middle", class: "chart-axis-title" }, svg)
      .textContent = d.x.label + unitLabel(d.x);
    el("text", { x: 12, y: (m.top + h - m.bottom) / 2, "text-anchor": "middle", class: "chart-axis-title",
                 transform: "rotate(-90 12 " + (m.top + h - m.bottom) / 2 + ")" }, svg)
      .textContent = d.y.label + unitLabel(d.y);
    all.forEach(function (p) { el("circle", { cx: x(p.x), cy: y(p.y), r: 3.25, class: "scatter-dot cmp-fill--" + (p.period + 1) }, svg); });
    d.periods.forEach(function (p, j) {
      if (!p.trend || !p.points.length) return;
      var xs = p.points.map(function (q) { return q[0]; });
      var a = Math.min.apply(null, xs), b = Math.max.apply(null, xs);
      el("line", { x1: x(a), y1: y(p.trend.intercept + p.trend.slope * a), x2: x(b), y2: y(p.trend.intercept + p.trend.slope * b),
                   class: "scatter-trend cmp--" + (j + 1) }, svg);
    });
    var ring = el("circle", { r: 6, class: "scatter-ring", visibility: "hidden" }, svg);
    var hit = el("rect", { x: m.left, y: m.top, width: w - m.left - m.right, height: h - m.top - m.bottom, class: "chart-hit" }, svg);
    hit.addEventListener("pointermove", function (event) {
      var box = svg.getBoundingClientRect();
      var px = (event.clientX - box.left) * (w / box.width), py = (event.clientY - box.top) * (h / box.height);
      var best = null, dist = 196;
      all.forEach(function (p) {
        var dd = (x(p.x) - px) * (x(p.x) - px) + (y(p.y) - py) * (y(p.y) - py);
        if (dd < dist) { dist = dd; best = p; }
      });
      if (!best) { ring.setAttribute("visibility", "hidden"); K.hideTooltip(); return; }
      ring.setAttribute("cx", x(best.x)); ring.setAttribute("cy", y(best.y)); ring.setAttribute("visibility", "visible");
      var lines = [{ text: K.dateText(toTime(best.day)) + (periods.length > 1 ? " · " + periods[best.period].label : ""), className: "tt-label" },
                   { text: d.x.name + ": " + unitText(best.x, d.x), className: "tt-value" },
                   { text: d.y.name + " " + d.when + ": " + unitText(best.y, d.y), className: "tt-value" }];
      K.showTooltip(lines, event.clientX, event.clientY);
    });
    hit.addEventListener("pointerleave", function () { ring.setAttribute("visibility", "hidden"); K.hideTooltip(); });

    var stats = node("ul", { className: "scatter-stats" });
    d.periods.forEach(function (p, j) {
      var item = node("li");
      item.appendChild(node("span", { className: "series-key series-key--" + (j + 1), "aria-hidden": "true" }));
      var text = periods.length > 1 ? periods[j].label + ": " : "";
      text += p.trend ? "r = " + number(p.trend.r, 2) + " (" + p.trend.words + ") · " + p.trend.n + " " + (i18n.days || "")
                      : (i18n.few || "") + " (" + p.points.length + ")";
      item.appendChild(document.createTextNode(text));
      stats.appendChild(item);
    });
    holder.appendChild(stats);
    holder.appendChild(node("p", { className: "board-note" }, i18n.unadjusted));
  }

  /* --- Boxplots ----------------------------------------------------------------------------- */

  function slotOf(d, periods, valueIndex, periodIndex) { return (periods.length > 1 ? periodIndex : valueIndex) + 1; }

  function periodLegend(holder, periods) {
    if (periods.length < 2) return;
    var legend = node("p", { className: "board-legend" });
    periods.forEach(function (p, j) { legend.appendChild(keyItem(j + 1, p.label)); });
    holder.appendChild(legend);
  }

  function drawBox(holder, d, periods, opts) {
    opts = opts || {};
    if (!d.boxes.length) { holder.appendChild(node("p", { className: "note" }, i18n.noValues)); return; }
    periodLegend(holder, periods);
    var w = Math.max(280, holder.clientWidth), m = { top: 18, right: 12, bottom: 30, left: 52 }, gap = 50;
    var panelH = d.values.length > 1 ? (opts.big ? Math.max(170, 520 / d.values.length) : 130) : (opts.big ? 400 : 210);
    if (opts.height) panelH = Math.max(60, (opts.height - m.top - m.bottom - (d.values.length - 1) * gap) / d.values.length);
    var h = m.top + d.values.length * panelH + (d.values.length - 1) * gap + m.bottom;
    var svg = el("svg", { viewBox: "0 0 " + w + " " + h, width: w, height: h, class: "chart-svg", role: "img",
                          "aria-label": d.values.map(function (v) { return v.label; }).join(", ") }, holder);
    var cats = d.categories.length, catW = (w - m.left - m.right) / Math.max(1, cats);
    var every = Math.max(1, Math.ceil(cats / Math.max(1, Math.floor((w - m.left - m.right) / 54))));
    d.values.forEach(function (meta, i) {
      var top = m.top + i * (panelH + gap), bottom = top + panelH;
      var boxes = d.boxes.filter(function (b) { return b.value === i; });
      var all = [];
      boxes.forEach(function (b) { all.push(b.low, b.high); b.outliers.forEach(function (o) { all.push(o[1]); }); });
      if (!all.length) all = [0, 1];
      var low = Math.min.apply(null, all), high = Math.max.apply(null, all), pad = (high - low || 1) * 0.06;
      var y = yAxis(svg, low - pad, high + pad, top, bottom, m.left, w - m.right, undefined, meta);
      el("text", { x: m.left, y: top - 6, class: "chart-panel-label" }, svg).textContent = meta.label + unitLabel(meta);
      boxes.forEach(function (b) {
        var inCat = boxes.filter(function (o) { return o.category === b.category; }).map(function (o) { return o.period; });
        var k = inCat.indexOf(b.period), count = inCat.length;
        var bw = Math.min(46, catW * 0.62 / count), cx = m.left + catW * b.category + catW / 2 + (k - (count - 1) / 2) * (bw + 3);
        var slot = slotOf(d, periods, i, b.period);
        if (b.few) {  // too few days for a box: the days themselves and their median
          b.outliers.forEach(function (o) { el("circle", { cx: cx, cy: y(o[1]), r: 3, class: "cmp-dot cmp--" + slot }, svg); });
          el("line", { x1: cx - bw / 3, x2: cx + bw / 3, y1: y(b.median), y2: y(b.median), class: "box-median" }, svg);
        } else {
        el("line", { x1: cx, x2: cx, y1: y(b.high), y2: y(b.low), class: "box-whisker cmp--" + slot }, svg);
        [b.low, b.high].forEach(function (v) { el("line", { x1: cx - bw / 4, x2: cx + bw / 4, y1: y(v), y2: y(v), class: "box-whisker cmp--" + slot }, svg); });
        el("rect", { x: cx - bw / 2, width: bw, y: y(b.q3), height: Math.max(1, y(b.q1) - y(b.q3)), rx: Math.min(3, bw / 4),
                     class: "box-body cmp--" + slot + " cmp-fill--" + slot }, svg);
        el("line", { x1: cx - bw / 2, x2: cx + bw / 2, y1: y(b.median), y2: y(b.median), class: "box-median" }, svg);
        b.outliers.forEach(function (o) { el("circle", { cx: cx, cy: y(o[1]), r: 2.5, class: "box-outlier cmp--" + slot }, svg); });
        }
        var hit = el("rect", { x: cx - Math.max(bw, 14) / 2, width: Math.max(bw, 14), y: top, height: panelH, class: "chart-hit" }, svg);
        hit.addEventListener("pointermove", function (event) {
          var lines = [{ text: (periods.length > 1 ? periods[b.period].label + " · " : "") + b.label, className: "tt-label" },
                       { text: meta.name, key: "cmp-" + slot, className: "tt-value" },
                       { text: i18n.median + ": " + unitText(b.median, meta), className: "tt-sub" },
                       { text: i18n.middleHalf + ": " + shown(b.q1, meta) + " – " + unitText(b.q3, meta), className: "tt-sub" },
                       { text: i18n.lowHigh + ": " + shown(b.min, meta) + " – " + unitText(b.max, meta), className: "tt-sub" },
                       { text: i18n.mean + ": " + unitText(b.mean, meta) + " · " + b.n + " " + (i18n.days || ""), className: "tt-sub" }];
          K.showTooltip(lines, event.clientX, event.clientY);
        });
        hit.addEventListener("pointerleave", K.hideTooltip);
      });
      d.categories.forEach(function (c, k) {
        if (k % every) return;
        el("text", { x: m.left + catW * (k + 0.5), y: bottom + 16, "text-anchor": "middle", class: "chart-axis" }, svg).textContent = c;
      });
    });
    holder.appendChild(node("p", { className: "board-note" }, i18n.boxHint));
  }

  /* --- Distribution -------------------------------------------------------------------------- */

  function drawHist(holder, d, periods, opts) {
    opts = opts || {};
    var panels = d.panels.filter(function (p) { return p.edges.length > 1; });
    if (!panels.length) { holder.appendChild(node("p", { className: "note" }, i18n.noValues)); return; }
    periodLegend(holder, periods);
    var w = Math.max(280, holder.clientWidth), m = { top: 18, right: 12, bottom: 30, left: 46 }, gap = 50;
    var panelH = panels.length > 1 ? (opts.big ? Math.max(160, 520 / panels.length) : 120) : (opts.big ? 380 : 200);
    if (opts.height) panelH = Math.max(60, (opts.height - m.top - m.bottom - (panels.length - 1) * gap) / panels.length);
    var h = m.top + panels.length * panelH + (panels.length - 1) * gap + m.bottom;
    var svg = el("svg", { viewBox: "0 0 " + w + " " + h, width: w, height: h, class: "chart-svg", role: "img",
                          "aria-label": d.values.map(function (v) { return v.label; }).join(", ") }, holder);
    panels.forEach(function (panelData, i) {
      var meta = d.values[panelData.value], edges = panelData.edges;
      var top = m.top + i * (panelH + gap), bottom = top + panelH;
      var shares = panelData.periods.map(function (p) { return p.counts.map(function (c) { return p.n ? c / p.n * 100 : 0; }); });
      var most = Math.max.apply(null, [1].concat.apply([], shares));
      var y = yAxis(svg, 0, most * 1.08, top, bottom, m.left, w - m.right, 0);
      el("text", { x: m.left, y: top - 6, class: "chart-panel-label" }, svg).textContent =
        meta.label + unitLabel(meta) + " · " + i18n.shareOfDays;
      var lo = edges[0], hi = edges[edges.length - 1];
      var x = function (v) { return m.left + (v - lo) / (hi - lo) * (w - m.left - m.right); };
      var count = panelData.periods.length;
      for (var b = 0; b < edges.length - 1; b++) {
        var x0 = x(edges[b]) + 1, x1 = x(edges[b + 1]) - 1, sub = (x1 - x0) / count;
        panelData.periods.forEach(function (p, j) {
          if (!p.counts.length || !p.counts[b]) return;
          var slot = slotOf(d, periods, panelData.value, j);
          el("rect", { x: x0 + j * sub, width: Math.max(1, sub - (count > 1 ? 1 : 0)), y: y(shares[j][b]), height: bottom - y(shares[j][b]),
                       rx: Math.min(2, sub / 3), class: "cmp-bar cmp-fill--" + slot }, svg);
        });
        (function (bin) {
          var hit = el("rect", { x: x(edges[bin]), width: x(edges[bin + 1]) - x(edges[bin]), y: top, height: panelH, class: "chart-hit" }, svg);
          hit.addEventListener("pointermove", function (event) {
            var lines = [{ text: shown(edges[bin], meta) + " – " + unitText(edges[bin + 1], meta), className: "tt-label" }];
            panelData.periods.forEach(function (p, j) {
              if (!p.counts.length) return;
              lines.push({ text: (periods.length > 1 ? periods[j].label + ": " : "") + p.counts[bin] + " " + (i18n.days || "") +
                           " (" + number(shares[j][bin], 0) + " %)", key: "cmp-" + slotOf(d, periods, panelData.value, j), className: "tt-value" });
            });
            K.showTooltip(lines, event.clientX, event.clientY);
          });
          hit.addEventListener("pointerleave", K.hideTooltip);
        })(b);
      }
      panelData.periods.forEach(function (p, j) {
        if (p.median === null) return;
        var slot = slotOf(d, periods, panelData.value, j);
        el("line", { x1: x(p.median), x2: x(p.median), y1: top - 2, y2: bottom, class: "hist-median" }, svg);
        el("circle", { cx: x(p.median), cy: top - 2, r: 4.5, class: "cmp-marker cmp--" + slot + " cmp-fill--" + slot }, svg);
      });
      el("line", { x1: m.left, x2: w - m.right, y1: bottom, y2: bottom, class: "chart-baseline" }, svg);
      var histTicks = K.ticksFor(lo, hi, Math.max(3, Math.floor(w / 120)), meta);
      histTicks.forEach(function (v) {
        if (v < lo || v > hi) return;
        el("text", { x: x(v), y: bottom + 16, "text-anchor": "middle", class: "chart-axis" }, svg).textContent = K.tickText(v, meta, histTicks);
      });
    });
    var stats = node("ul", { className: "scatter-stats" });
    panels.forEach(function (panelData) {
      var meta = d.values[panelData.value];
      panelData.periods.forEach(function (p, j) {
        if (p.median === null) return;
        var li = node("li");
        li.appendChild(node("span", { className: "series-key series-key--" + slotOf(d, periods, panelData.value, j), "aria-hidden": "true" }));
        li.appendChild(document.createTextNode((periods.length > 1 ? periods[j].label + " · " : "") + meta.name + ": " + i18n.median + " " +
          unitText(p.median, meta) + " · " + i18n.mean + " " + unitText(p.mean, meta) + " · " + p.n + " " + (i18n.days || "")));
        stats.appendChild(li);
      });
    });
    holder.appendChild(stats);
  }

  /* --- Calendar ----------------------------------------------------------------------------- */

  function drawCalendar(holder, d, periods) {
    var meta = d.value, breaks = d.breaks;
    var any = d.periods.some(function (p) { return p.days.some(function (x) { return x[1] !== null; }); });
    if (!any) { holder.appendChild(node("p", { className: "note" }, i18n.noValues)); return; }
    var step = function (v) {
      if (v === null) return 0;
      if (!breaks.length) return 4;
      for (var k = 1; k < breaks.length - 1; k++) if (v < breaks[k]) return k;
      return breaks.length - 1;
    };
    var weekdayName = function (i) { return new Intl.DateTimeFormat(K.lang, { weekday: "short", timeZone: "UTC" }).format(new Date(Date.UTC(2024, 0, 1 + i))); };
    var monthName = function (i) { return new Intl.DateTimeFormat(K.lang, { month: "short", timeZone: "UTC" }).format(new Date(Date.UTC(2024, i, 1))); };
    var w = Math.max(300, holder.clientWidth), left = 30;
    var cell = Math.max(6, Math.min(16, Math.floor((w - left - 4) / 54) - 2)), pitch = cell + 2;
    d.periods.forEach(function (period, j) {
      var years = {};
      period.days.forEach(function (x) { var y = x[0].slice(0, 4); (years[y] = years[y] || []).push(x); });
      Object.keys(years).sort().reverse().forEach(function (year) {
        var days = years[year];
        var jan1 = Date.UTC(+year, 0, 1), offset = (new Date(jan1).getUTCDay() + 6) % 7;  // Monday = 0
        var title = node("h3", { className: "calendar-year" }, (periods.length > 1 ? periods[j].label + " · " : "") + year);
        holder.appendChild(title);
        var cw = left + 54 * pitch, ch = 16 + 7 * pitch;
        var svg = el("svg", { viewBox: "0 0 " + cw + " " + ch, width: cw, height: ch, class: "chart-svg calendar-svg", role: "img",
                              "aria-label": meta.label + " " + year }, holder);
        [0, 2, 4].forEach(function (i) {
          el("text", { x: left - 4, y: 16 + i * pitch + cell - 1, "text-anchor": "end", class: "chart-axis calendar-label" }, svg).textContent = weekdayName(i);
        });
        for (var mo = 0; mo < 12; mo++) {
          var week = Math.floor(((Date.UTC(+year, mo, 1) - jan1) / DAY + offset) / 7);
          el("text", { x: left + week * pitch, y: 10, class: "chart-axis calendar-label" }, svg).textContent = monthName(mo);
        }
        days.forEach(function (x) {
          var t = toTime(x[0]), index = (t - jan1) / DAY + offset;
          var rect = el("rect", { x: left + Math.floor(index / 7) * pitch, y: 16 + (index % 7) * pitch, width: cell, height: cell, rx: 2,
                                  class: "heat heat-" + step(x[1]) }, svg);
          rect.dataset.day = x[0];
          if (x[1] !== null) rect.dataset.value = x[1];
        });
        svg.addEventListener("pointermove", function (event) {
          var target = event.target;
          if (!target.dataset || !target.dataset.day) { K.hideTooltip(); return; }
          K.showTooltip([{ text: K.dateText(toTime(target.dataset.day)), className: "tt-label" },
                         { text: target.dataset.value !== undefined ? unitText(+target.dataset.value, meta) : i18n.noValue, className: "tt-value" }],
                        event.clientX, event.clientY);
        });
        svg.addEventListener("pointerleave", K.hideTooltip);
      });
    });
    if (breaks.length) {
      var legend = node("p", { className: "board-legend heat-legend" });
      legend.appendChild(document.createTextNode(shown(breaks[0], meta) + " "));
      for (var k = 1; k < breaks.length; k++) legend.appendChild(node("span", { className: "heat-key heat-" + k, "aria-hidden": "true" }));
      legend.appendChild(document.createTextNode(" " + unitText(breaks[breaks.length - 1], meta)));
      legend.appendChild(node("span", { className: "heat-key heat-0 heat-key--gap", "aria-hidden": "true" }));
      legend.appendChild(document.createTextNode(" " + i18n.noValue));
      holder.appendChild(legend);
    }
    holder.appendChild(node("p", { className: "board-note" }, i18n.calendarHint));
  }


  /* --- A value in a normal range (the HRV analysis) ------------------------------------------- */

  function drawBand(holder, data, periods, opts) {
    opts = opts || {};
    var rows = data.band.map(function (r) { return { t: Date.parse(r.day + "T00:00:00Z"), r: r }; });
    if (!rows.length) { holder.appendChild(node("p", { className: "note" }, i18n.noValues)); return; }
    (function () {
      var start = rows[0].t - DAY, end = rows[rows.length - 1].t + DAY;
      var w = Math.max(280, holder.clientWidth), h = opts.height ? Math.max(120, opts.height) : 280;
      var m = { top: 12, right: 16, bottom: 28, left: 52 };
      var values = [];
      rows.forEach(function (p) { values.push(p.r.low, p.r.high, p.r.value); if (p.r.daily !== null) values.push(p.r.daily); });
      var low = Math.min.apply(null, values), high = Math.max.apply(null, values);
      var spread = (high - low) || 1;
      low -= spread * 0.05; high += spread * 0.05;
      var bandMeta = { unit: data.unit, decimals: data.decimals || 0, duration: data.duration, code: data.code };
      var axis = K.axisRange(low, high, 4, bandMeta, data.code ? K.axisFor(data.code) : {});
      var ticks = axis.ticks;
      low = axis.low; high = axis.high;
      var x = function (t) { return m.left + (t - start) / (end - start) * (w - m.left - m.right); };
      var y = function (v) { return h - m.bottom - (v - low) / (high - low) * (h - m.top - m.bottom); };
      var svg = el("svg", { viewBox: "0 0 " + w + " " + h, width: w, height: h, class: "chart-svg", role: "img",
                            "aria-label": holder.getAttribute("aria-label") || "" }, holder);
      ticks.forEach(function (v) {
        el("line", { x1: m.left, x2: w - m.right, y1: y(v), y2: y(v), class: "chart-grid" }, svg);
        var label = el("text", { x: m.left - 8, y: y(v) + 4, "text-anchor": "end", class: "chart-axis" }, svg);
        label.textContent = K.tickText(v, bandMeta, ticks);
      });
      // the normal range as a wash, broken where days are missing
      var segments = [], current = [];
      rows.forEach(function (p, i) {
        if (i && p.t - rows[i - 1].t > 7 * DAY) { segments.push(current); current = []; }
        current.push(p);
      });
      segments.push(current);
      // days of being ill (ADR-0164) as a column behind: they do not count for the range
      var ill = rows.filter(function (p) { return p.r.ill; });
      var dayWidth = (x(start + DAY) - x(start));
      ill.forEach(function (p) {
        el("rect", { x: x(p.t) - dayWidth / 2, y: m.top, width: dayWidth, height: h - m.top - m.bottom, class: "chart-ill" }, svg);
      });
      segments.forEach(function (seg) {
        if (seg.length < 2) return;
        var d = seg.map(function (p, i) { return (i ? "L" : "M") + x(p.t).toFixed(1) + "," + y(p.r.high).toFixed(1); }).join("") +
          seg.slice().reverse().map(function (p) { return "L" + x(p.t).toFixed(1) + "," + y(p.r.low).toFixed(1); }).join("") + "Z";
        el("path", { d: d, class: "chart-band" }, svg);
      });
      var dec = data.decimals === undefined ? 0 : data.decimals;
      rows.forEach(function (p) {
        if (p.r.daily === null) return;
        el("circle", { cx: x(p.t), cy: y(p.r.daily), r: 2.5, class: "chart-dot chart-dot--context" }, svg);
        if (p.r.unusual) el("circle", { cx: x(p.t), cy: y(p.r.daily), r: 5, class: "chart-dot--unusual" }, svg);
      });
      el("path", { d: K.linePath(rows.map(function (p) { return { t: p.t, v: p.r.value }; }), x, y, 7), class: "chart-line chart-line--mean" }, svg);
      K.timeAxis(svg, x, start, end, w, h, m);
      if (K.unitAfter(bandMeta)) {  // the unit at the axis (ADR-0071)
        var axisUnit = el("text", { x: m.left - 8, y: m.top - 2, "text-anchor": "end", class: "chart-axis" }, svg);
        axisUnit.textContent = data.unit;
      }
      // what is what: the band belongs to the 7-day average, not to single days (ADR-0071)
      var legend = node("ul", { className: "chart-legend band-legend" });
      [["band", i18n.bandLegendRange], ["mean", i18n.bandMean], ["daily", i18n.bandLegendDays],
       ["unusual", i18n.bandLegendUnusual], ["ill", ill.length ? i18n.bandLegendIll : ""]].forEach(function (item) {
        if (!item[1]) return;
        var li = node("li", { className: "band-legend-" + item[0] });
        li.appendChild(node("span", { className: "band-key band-key--" + item[0] }));
        li.appendChild(document.createTextNode(item[1]));
        legend.appendChild(li);
      });
      holder.appendChild(legend);

      var cross = el("line", { y1: m.top, y2: h - m.bottom, class: "chart-cross", visibility: "hidden" }, svg);
      var dot = el("circle", { r: 5, class: "chart-end", visibility: "hidden" }, svg);
      var hit = el("rect", { x: m.left, y: m.top, width: w - m.left - m.right, height: h - m.top - m.bottom, class: "chart-hit" }, svg);
      var nearest = function (t) { return rows.reduce(function (a, p) { return Math.abs(p.t - t) < Math.abs(a.t - t) ? p : a; }); };
      var markAt = function (near, locked) {
        cross.setAttribute("x1", x(near.t)); cross.setAttribute("x2", x(near.t)); cross.setAttribute("visibility", "visible");
        cross.classList.toggle("chart-cross--locked", Boolean(locked));
        dot.setAttribute("cx", x(near.t)); dot.setAttribute("cy", y(near.r.value)); dot.setAttribute("visibility", "visible");
      };
      var unmark = function () { cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); };
      var me = sync.add({ svg: svg, hide: unmark, show: function (t, locked) {
        var near = nearest(t);
        if (Math.abs(near.t - t) > DAY) { unmark(); return; }
        markAt(near, locked);
      } });
      hit.addEventListener("click", function (event) {
        var box = svg.getBoundingClientRect();
        sync.lock(nearest(start + ((event.clientX - box.left) * (w / box.width) - m.left) / (w - m.left - m.right) * (end - start)).t);
      });
      hit.addEventListener("pointermove", function (event) {
        var box = svg.getBoundingClientRect();
        var t = start + ((event.clientX - box.left) * (w / box.width) - m.left) / (w - m.left - m.right) * (end - start);
        var near = nearest(t);
        markAt(near, sync.locked === near.t);
        sync.show(me, near.t);
        var u = K.unitAfter(bandMeta) ? " " + data.unit : "";
        var lines = [{ text: shown(near.r.value, bandMeta, dec) + u + " · " + (i18n.bandMean || ""), key: "mean" },
                     { text: (i18n.bandRange || "") + " " + shown(near.r.low, bandMeta, dec) + "–" + shown(near.r.high, bandMeta, dec) + u, key: "band" }];
        if (near.r.daily !== null) lines.push({ text: (i18n.bandDay || i18n.bandNight || "") + " " + shown(near.r.daily, bandMeta, dec) + u +
                                                  (near.r.unusual ? " · " + (i18n.bandUnusual || "") : "") +
                                                  (near.r.ill ? " · " + (i18n.bandIll || "") : ""), key: "daily" });
        lines.push({ text: K.dateText(near.t) });
        K.showTooltip(lines, event.clientX, event.clientY);
      });
      hit.addEventListener("pointerleave", function () {
        K.hideTooltip(); sync.leave();
      });
    })();
  }


  /* --- Table -------------------------------------------------------------------------------- */

  function drawTable(holder, d, periods) {
    var many = periods.length > 1;
    var summed = d.values.map(function (v, i) {
      return d.rows.some(function (row) { return row.cells[i].sum !== undefined; });
    });
    var wrap = node("div", { className: "table-wrap" });
    wrap.tabIndex = 0;  // a table wider than the screen scrolls with the keyboard too
    wrap.setAttribute("role", "region");
    wrap.setAttribute("aria-label", i18n.asTable || "");
    var table = node("table", { className: "board-table" });
    var head = node("tr");
    var rowsName = { period: i18n.period, month: i18n.month, week: i18n.week, weekday: i18n.weekday };
    head.appendChild(node("th", { scope: "col" }, rowsName[d.group] || i18n.period));
    d.values.forEach(function (v, i) {
      var th = node("th", { scope: "col", className: "num" }, v.label + unitLabel(v));
      th.appendChild(node("span", { className: "th-sub" }, summed[i] ? (i18n.tableSum || "") : (i18n.tablePerDay || "")));
      head.appendChild(th);
    });
    var thead = node("thead"); thead.appendChild(head); table.appendChild(thead);
    var body = node("tbody");
    d.rows.forEach(function (row) {
      var tr = node("tr");
      var th = node("th", { scope: "row" });
      if (many) th.appendChild(node("span", { className: "series-key series-key--" + (row.period + 1), "aria-hidden": "true" }));
      th.appendChild(document.createTextNode(row.label));
      var covered = Math.max.apply(null, [0].concat(row.cells.map(function (c) { return c.n; })));
      if (row.expected && covered < row.expected) {  // the period covers only part of it, or days are missing
        th.appendChild(node("span", { className: "row-cover" }, (i18n.tableCover || "").replace("%(n)s", covered).replace("%(m)s", row.expected)));
      }
      tr.appendChild(th);
      row.cells.forEach(function (cell, i) {
        var meta = d.values[i];
        var td = node("td", { className: "num", title: cell.n + " " + (i18n.days || "") });
        var shown = summed[i] && cell.sum !== undefined ? cell.sum : cell.mean;
        td.textContent = shown === null || shown === undefined ? "–" : K.bare(shown, meta);
        if (summed[i] && cell.mean !== null) td.title = K.bare(cell.mean, meta) + " " + (i18n.tablePerDay || "") + " · " + td.title;
        if (cell.delta !== undefined) {
          // arrows and words, no colour: whether higher is better depends on the value
          var zero = Math.round(Math.abs(cell.delta) * Math.pow(10, meta.decimals)) === 0;  // rounds to nothing
          td.appendChild(node("span", { className: "delta" }, " " + (zero ? "＝ " + K.bare(0, meta) :
            (cell.delta > 0 ? "▲ " : "▼ ") + change(cell.delta, meta, meta.decimals))));
        }
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
    table.appendChild(body);
    wrap.appendChild(table);
    if (d.group === "month" || d.group === "week") wrap.appendChild(node("p", { className: "board-note" }, i18n.tableDelta));
    holder.appendChild(wrap);
  }

  /* --- CSV ---------------------------------------------------------------------------------- */

  function csv(chart, d, periods, title) {
    var rows = [];
    var q = function (v) { v = v === null || v === undefined ? "" : String(v); return /[",\n;]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
    if (chart.type === "pattern") {
      rows.push(["date", d.value.label]);
      d.daily.forEach(function (p) { rows.push([p[0], p[1]]); });
    } else if (chart.type === "scatter") {
      rows.push(["date", "period", d.x.label, d.y.label + " " + d.when]);
      d.periods.forEach(function (p, j) { p.points.forEach(function (pt) { rows.push([pt[2], periods[j].label, pt[0], pt[1]]); }); });
    } else if (chart.type === "box") {
      rows.push(["value", "period", "group", "n", "min", "q1", "median", "q3", "max", "mean"]);
      d.boxes.forEach(function (b) { rows.push([d.values[b.value].label, periods[b.period].label, b.label, b.n, b.min, b.q1, b.median, b.q3, b.max, b.mean]); });
    } else if (chart.type === "hist") {
      rows.push(["value", "period", "from", "to", "days"]);
      d.panels.forEach(function (panelData) {
        panelData.periods.forEach(function (p, j) {
          p.counts.forEach(function (c, b) { rows.push([d.values[panelData.value].label, periods[j].label, panelData.edges[b], panelData.edges[b + 1], c]); });
        });
      });
    } else if (chart.type === "calendar") {
      rows.push(["date", d.value.label]);
      d.periods.forEach(function (p) { p.days.forEach(function (x) { if (x[1] !== null) rows.push([x[0], x[1]]); }); });
    } else if (chart.type === "table") {
      rows.push(["row"].concat(d.values.map(function (v) { return v.label; })));
      d.rows.forEach(function (r) { rows.push([r.label].concat(r.cells.map(function (c) { return c.mean; }))); });
    } else {
      rows.push(["date", "period", "value", "number"]);
      d.series.forEach(function (s) {
        s.points.forEach(function (p) { rows.push([p[0], periods[s.period].label, d.values[s.value].label, p[1]]); });
        (s.ma || []).forEach(function (m) {
          var name = d.values[s.value].label + " · " + format(i18n.maLong, m.w);
          m.points.forEach(function (p) { rows.push([p[0], periods[s.period].label, name, p[1]]); });
        });
      });
    }
    var blob = new Blob([rows.map(function (r) { return r.map(q).join(","); }).join("\n")], { type: "text/csv" });
    var link = node("a", { href: URL.createObjectURL(blob), download: "kindly-" + title.replace(/[^\w\-äöüÄÖÜß]+/g, "_") + ".csv" });
    document.body.appendChild(link);
    link.click();
    setTimeout(function () { URL.revokeObjectURL(link.href); link.remove(); }, 1000);
  }

  /* --- Patterns of one value ------------------------------------------------------------------ */

  function panel(holder, title, wide) {
    var box = node("section", { className: "pattern-panel" + (wide ? " pattern-panel--wide" : "") });
    box.appendChild(node("h3", { className: "pattern-title" }, title));
    holder.appendChild(box);
    return box;
  }

  function caption(box, text) { if (text) box.appendChild(node("p", { className: "board-note" }, text)); }

  function frame(box, w, h) {
    return el("svg", { viewBox: "0 0 " + w + " " + h, width: w, height: h, class: "chart-svg" }, box);
  }

  function yAxis(svg, low, high, top, bottom, left, right, decimals, meta) {
    var axis = K.axisRange(low, high, 4, meta, meta && meta.code ? K.axisFor(axisKey(meta)) : {});
    var ticks = axis.ticks;
    low = axis.low; high = axis.high;
    var y = function (v) { return bottom - (v - low) / (high - low || 1) * (bottom - top); };
    ticks.forEach(function (v) {
      el("line", { x1: left, x2: right, y1: y(v), y2: y(v), class: "chart-grid" }, svg);
      el("text", { x: left - 6, y: y(v) + 4, "text-anchor": "end", class: "chart-axis" }, svg).textContent =
        meta ? K.tickText(v, meta, ticks) : number(v, decimals === undefined ? K.tickDecimals(ticks) : decimals);
    });
    return y;
  }

  /* Dots with their middle half, one per category (weekdays, months). */
  function dots(box, rows, labels, meta) {
    var w = Math.max(260, box.clientWidth), h = 200, m = { top: 12, right: 10, bottom: 26, left: 48 };
    var known = rows.filter(function (r) { return r.mean !== null && r.mean !== undefined; });
    if (!known.length) return;
    var values = [];
    known.forEach(function (r) { values.push(r.mean); if (r.q1 !== undefined && r.q1 !== null) values.push(r.q1, r.q3); });
    var low = Math.min.apply(null, values), high = Math.max.apply(null, values), pad = (high - low || 1) * 0.08;
    var svg = frame(box, w, h);
    var y = yAxis(svg, low - pad, high + pad, m.top, h - m.bottom, m.left, w - m.right, undefined, meta);
    var stepX = (w - m.left - m.right) / rows.length;
    rows.forEach(function (r, i) {
      var cx = m.left + stepX * (i + 0.5);
      el("text", { x: cx, y: h - 8, "text-anchor": "middle", class: "chart-axis" }, svg).textContent = labels[i];
      if (r.mean === null || r.mean === undefined) return;
      if (r.q1 !== undefined && r.q1 !== null) el("line", { x1: cx, x2: cx, y1: y(r.q3), y2: y(r.q1), class: "dot-range" }, svg);
      var dot = el("circle", { cx: cx, cy: y(r.mean), r: 4.5, class: "dot-mean" }, svg);
      el("title", {}, dot).textContent = labels[i] + ": " + unitText(r.mean, meta) + " · " + r.n + " " + (i18n.days || "");
    });
  }

  function drawPattern(holder, d, periods, opts) {
    var meta = d.value, lang = K.lang;
    var grid = node("div", { className: "pattern-grid" });
    holder.appendChild(grid);
    var daily = d.daily.map(function (p) { return { t: toTime(p[0]), v: p[1] }; });
    if (daily.length < 2) { grid.appendChild(node("p", { className: "note" }, i18n.noValues)); return; }

    // 1. level, trend and changes of level
    var box = panel(grid, i18n.patternLevel, true);
    var w = Math.max(300, holder.clientWidth - 2), h = opts && opts.big ? 300 : 220, m = { top: 22, right: 12, bottom: 26, left: 52 };
    var start = daily[0].t - DAY, end = daily[daily.length - 1].t + DAY;
    var x = function (t) { return m.left + (t - start) / (end - start) * (w - m.left - m.right); };
    var level = d.trend ? d.trend.level.map(function (p) { return { t: toTime(p[0]), v: p[1] }; }) : [];
    var vals = daily.map(function (p) { return p.v; });
    var low = Math.min.apply(null, vals), high = Math.max.apply(null, vals), pad = (high - low || 1) * 0.06;
    var svg = frame(box, w, h);
    var y = yAxis(svg, low - pad, high + pad, m.top, h - m.bottom, m.left, w - m.right, undefined, meta);
    K.timeAxis(svg, x, start, end, w, h, m);
    el("path", { d: K.linePath(daily, x, y, 7), class: "chart-line chart-line--context" }, svg);
    if (level.length > 1) el("path", { d: K.linePath(level, x, y, 7), class: "chart-line chart-line--mean" }, svg);
    if (d.trend && d.trend.line) {
      var tl = d.trend.line;
      el("line", { x1: x(toTime(tl.start)), y1: y(tl.from), x2: x(toTime(tl.end)), y2: y(tl.to),
                   class: "layer-trend pattern-trend" + (tl.direction === "none" ? " layer-trend--none" : "") }, svg);
    }
    d.changes.forEach(function (c) {
      var cx = x(toTime(c.day));
      el("line", { x1: cx, x2: cx, y1: m.top - 8, y2: h - m.bottom, class: "change-line" }, svg);
      el("text", { x: cx + 4, y: m.top - 10, class: "chart-axis" }, svg).textContent =
        "Ø " + shown(c.before, meta) + " → " + shown(c.after, meta);
    });
    var trendText = "";
    if (d.trend) {
      trendText = i18n.trendIs + " " + d.trend.words + ": " + change(d.trend.slope, meta, meta.decimals + 1) +
        (K.unitAfter(meta) ? " " + meta.unit : "") + " " + i18n.per30 + " (" + i18n.range95 + " " + change(d.trend.low, meta, meta.decimals + 1) +
        " … " + change(d.trend.high, meta, meta.decimals + 1) + ").";
    }
    caption(box, i18n.levelHint + " " + trendText + (d.changes.length ? " " + i18n.changesHint : ""));

    // 2. weekdays
    if (d.weekdays) {
      box = panel(grid, i18n.patternWeekdays);
      var names = [0, 1, 2, 3, 4, 5, 6].map(function (i) {
        return new Intl.DateTimeFormat(lang, { weekday: "short", timeZone: "UTC" }).format(new Date(Date.UTC(2024, 0, 1 + i)));
      });
      dots(box, d.weekdays.days, names, meta);
      caption(box, i18n.weekdaysHint + " " + (d.weekdays.words ? i18n.difference + ": " + d.weekdays.words + "." : ""));
    }

    // 3. months of the year
    if (d.months) {
      box = panel(grid, i18n.patternMonths);
      var months = d.months.map(function (r) {
        return new Intl.DateTimeFormat(lang, { month: "narrow", timeZone: "UTC" }).format(new Date(Date.UTC(2024, r.month - 1, 1)));
      });
      dots(box, d.months, months, meta);
      caption(box, i18n.monthsHint);
    }

    // 4. recurring rhythms: autocorrelation
    if (d.acf) {
      box = panel(grid, i18n.patternRhythm);
      var aw = Math.max(260, box.clientWidth), ah = 200, am = { top: 12, right: 10, bottom: 26, left: 40 };
      var rs = d.acf.values.map(function (v) { return v.r === null ? 0 : v.r; }).concat([d.acf.bound, -d.acf.bound]);
      var asvg = frame(box, aw, ah);
      var ay = yAxis(asvg, Math.min.apply(null, rs.concat([-0.2])), Math.max.apply(null, rs.concat([0.4])), am.top, ah - am.bottom, am.left, aw - am.right, 1);
      var bw = (aw - am.left - am.right) / d.acf.values.length;
      el("rect", { x: am.left, width: aw - am.left - am.right, y: ay(d.acf.bound), height: ay(-d.acf.bound) - ay(d.acf.bound), class: "chart-band" }, asvg);
      d.acf.values.forEach(function (v, i) {
        if (v.r === null) return;
        var peak = d.acf.peaks.indexOf(v.lag) >= 0;
        var bar = el("rect", { x: am.left + i * bw + bw * 0.15, width: bw * 0.7, y: Math.min(ay(v.r), ay(0)), height: Math.abs(ay(0) - ay(v.r)),
                               rx: 1.5, class: peak ? "acf-bar acf-bar--peak" : "acf-bar" }, asvg);
        el("title", {}, bar).textContent = v.lag + " " + (i18n.days || "") + ": r = " + number(v.r, 2);
        if (v.lag % 7 === 0) el("text", { x: am.left + (i + 0.5) * bw, y: ah - 8, "text-anchor": "middle", class: "chart-axis" }, asvg).textContent = v.lag;
      });
      caption(box, i18n.rhythmHint + " " + (d.acf.peaks.length ? i18n.recurring + " " + d.acf.peaks.join(", ") + " " + (i18n.days || "") + "." : i18n.noRhythm));
    }
  }

  /* --- A text alternative for every chart over time (WCAG 1.1.1, ADR-0071) -------------------------
     One sentence per value (period, latest, lowest and highest) for screen readers, and the values
     as a table to open: the same numbers without the picture, also for touch and keyboard. */

  function columnsOf(d, periods) {
    if (d.type === "band") {
      return [{ name: i18n.bandMean, unit: d.unit, decimals: d.decimals || 0, duration: d.duration,
                points: d.band.map(function (r) { return { t: toTime(r.day), v: r.value }; }) },
              { name: i18n.bandLegendDays || i18n.bandDay, unit: d.unit, decimals: d.decimals || 0, duration: d.duration,
                points: d.band.filter(function (r) { return r.daily !== null; }).map(function (r) { return { t: toTime(r.day), v: r.daily }; }) }];
    }
    if (d.type !== "line" || periods.length > 1 || !d.series) return null;
    return d.series.map(function (s) {
      var meta = d.values[s.value];
      return { name: meta.name, unit: meta.unit, decimals: meta.decimals, clock: meta.clock, duration: meta.duration,
               points: s.points.map(function (p) { return { t: toTime(p[0]), v: p[1] }; }) };
    });
  }

  /* Statistical values on request (request, 2026-12-08: per value count, mean, median, spread, range of the day
     values; per pair the correlations and the effect the analysis uses (after trend and weekday). Closed by
     default: the simple view stays simple. */
  function pValue(p) { return p < 0.001 ? "< " + number(0.001, 3) : number(p, p < 0.01 ? 3 : 2); }

  function statsBox(holder, d, periods) {
    var box = node("details", { className: "chart-data chart-stats no-print" });
    box.appendChild(node("summary", {}, i18n.statsTitle || ""));
    d.stats.forEach(function (st, j) {
      if (periods.length > 1) box.appendChild(node("h4", { className: "chart-stats-period" }, periods[j].label));
      var wrap = node("div", { className: "table-scroll" });
      var table = node("table", { className: "chart-data-table chart-stats-table" });
      var head = node("tr");
      [i18n.statsValue, i18n.days, i18n.mean, i18n.median, i18n.statsSd, i18n.lowest, i18n.highest].forEach(function (t, k) {
        head.appendChild(node("th", { scope: "col", className: k ? "num" : "" }, t || ""));
      });
      table.appendChild(node("thead")).appendChild(head);
      var body = node("tbody");
      st.values.forEach(function (v, i) {
        var meta = d.values[i], row = node("tr");
        row.appendChild(node("th", { scope: "row" }, meta.name + unitLabel(meta)));
        row.appendChild(node("td", { className: "num" }, number(v.n, 0)));
        ["mean", "median", "sd", "min", "max"].forEach(function (k) {
          var text = v[k] === undefined ? "–" : (k === "sd" ? (meta.clock ? K.minutesText(v.sd) : (meta.duration ? K.minutesText(v.sd * meta.duration)
                                                                                         : number(v.sd, meta.decimals + 1)))
                                                             : shown(v[k], meta, k === "mean" ? meta.decimals + 1 : meta.decimals));
          row.appendChild(node("td", { className: "num" }, text));
        });
        body.appendChild(row);
      });
      table.appendChild(body);
      wrap.appendChild(table);
      box.appendChild(wrap);
      if (!st.pairs.length) return;
      var pwrap = node("div", { className: "table-scroll" });
      var pairs = node("table", { className: "chart-data-table chart-stats-table" });
      var phead = node("tr");
      [i18n.statsPair, i18n.days, "r", "ρ", i18n.statsEffect, i18n.range95, "p"].forEach(function (t, k) {
        phead.appendChild(node("th", { scope: "col", className: k ? "num" : "" }, t || ""));
      });
      pairs.appendChild(node("thead")).appendChild(phead);
      var pbody = node("tbody");
      st.pairs.forEach(function (r) {
        var row = node("tr");
        row.appendChild(node("th", { scope: "row" }, r.x + " → " + r.y + " " + r.when));
        row.appendChild(node("td", { className: "num" }, number(r.n, 0)));
        row.appendChild(node("td", { className: "num" }, r.r === undefined ? "–" : number(r.r, 2)));
        row.appendChild(node("td", { className: "num" }, r.rho === undefined ? "–" : number(r.rho, 2)));
        if (r.effect === undefined) {
          row.appendChild(node("td", { className: "num", colSpan: 3 }, i18n.statsFew || "–"));
        } else {
          row.appendChild(node("td", { className: "num" }, number(r.effect, 2)));
          row.appendChild(node("td", { className: "num" }, number(r.low, 2) + " … " + number(r.high, 2)));
          row.appendChild(node("td", { className: "num" }, pValue(r.p)));
        }
        pbody.appendChild(row);
      });
      pairs.appendChild(pbody);
      pwrap.appendChild(pairs);
      box.appendChild(pwrap);
    });
    box.appendChild(node("p", { className: "board-note" }, i18n.statsHint || ""));
    holder.appendChild(box);
  }

  function describe(holder, d, periods, withTable) {
    var columns = columnsOf(d, periods);
    if (!columns || !columns.some(function (c) { return c.points.length; })) return;
    var said = columns.filter(function (c) { return c.points.length; }).map(function (c) {
      var values = c.points.map(function (p) { return p.v; });
      var low = Math.min.apply(null, values), high = Math.max.apply(null, values);
      var last = c.points[c.points.length - 1];
      var meta = c;
      return c.name + ": " + K.dateText(c.points[0].t) + " – " + K.dateText(last.t) + ", " + (i18n.latest || "") + " " +
        unitText(last.v, meta) + ", " + (i18n.lowest || "") + " " + unitText(low, meta) + ", " + (i18n.highest || "") + " " + unitText(high, meta) + ".";
    }).join(" ");
    var svg = holder.querySelector("svg.chart-svg");
    if (svg) svg.setAttribute("aria-label", said);
    if (!withTable) return;  // in a small widget: the sentence only (the value's page has the table)
    if (d.stats && d.stats.length) statsBox(holder, d, periods);
    var box = node("details", { className: "chart-data no-print" });
    box.appendChild(node("summary", {}, i18n.asTable || ""));
    box.appendChild(node("p", { className: "visually-hidden" }, said));
    var table = node("table", { className: "chart-data-table" });
    var head = node("tr");
    head.appendChild(node("th", { scope: "col" }, i18n.day || ""));
    columns.forEach(function (c) { head.appendChild(node("th", { scope: "col" }, c.name + unitLabel(c))); });
    table.appendChild(node("thead")).appendChild(head);
    var days = {};
    columns.forEach(function (c, i) { c.points.forEach(function (p) { (days[p.t] = days[p.t] || {})[i] = p.v; }); });
    var body = node("tbody");
    Object.keys(days).map(Number).sort(function (a, b) { return b - a; }).forEach(function (t) {  // newest first
      var row = node("tr");
      row.appendChild(node("th", { scope: "row" }, K.dateText(t)));
      columns.forEach(function (c, i) { row.appendChild(node("td", {}, days[t][i] === undefined ? "–" : shown(days[t][i], c))); });
      body.appendChild(row);
    });
    table.appendChild(body);
    box.appendChild(table);
    holder.appendChild(box);
  }

  /* The value axis as the person wants it (request, 2026-12-08: a closed "Axis" panel above the charts with
     a value axis (not in small widgets, not for the common scale of several values). Changes redraw at once. */
  function axisValues(d) {
    if (d.type === "scatter") return [d.x, d.y];
    if (d.type === "box") return d.values;
    if ((!d.type || d.type === "line") && d.values && d.scale !== "common") return d.values;
    return [];
  }

  function adjustable(drawer) {
    return function (holder, d, periods, opts) {
      opts = opts || {};
      var values = opts.height || opts.axisDone ? [] : axisValues(d).filter(function (v) { return v && v.code; });
      if (!values.length) return drawer(holder, d, periods, opts);
      var bar = node("div", { className: "axis-bar no-print" });
      var body = node("div", { className: "axis-body" });
      holder.appendChild(bar);
      holder.appendChild(body);
      var again = Object.assign({}, opts, { axisDone: true });
      K.axisControl(bar, values.map(function (v) { return { code: axisKey(v), name: v.name || v.label, meta: v }; }), function () {
        body.textContent = "";
        drawer(body, d, periods, again);
      });
      return drawer(body, d, periods, again);
    };
  }
  var lineChart = adjustable(drawLine), scatterChart = adjustable(drawScatter), boxChart = adjustable(drawBox);

  function draw(holder, d, periods, opts) {  // any chart by its kind
    var kinds = { line: lineChart, scatter: scatterChart, table: drawTable, pattern: drawPattern, box: boxChart, hist: drawHist,
                  calendar: drawCalendar, band: drawBand };
    (kinds[d.type] || lineChart)(holder, d, periods, opts);
    describe(holder, d, periods, !(opts && opts.noTable));
  }

  window.kindlyBoardCharts = { node: node, line: lineChart, scatter: scatterChart, table: drawTable, pattern: drawPattern,
                               box: boxChart, hist: drawHist, calendar: drawCalendar, band: drawBand, draw: draw, describe: describe, csv: csv };
})();
