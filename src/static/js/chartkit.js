/*
 * The small chart kit shared by "My values" and the analysis page (ADR-0019,
 * ADR-0020): SVG elements, number and date formats, scales, lines, rolling
 * averages, the time axis and the one tooltip. Plain JavaScript, no library.
 */
(function () {
  "use strict";

  var SVG = "http://www.w3.org/2000/svg";
  var DAY = 86400000;
  var lang = document.documentElement.lang || "de";

  function number(value, decimals) {
    return new Intl.NumberFormat(lang, { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(value);
  }

  function dateText(time) {
    return new Intl.DateTimeFormat(lang, { weekday: "short", day: "2-digit", month: "2-digit", year: "2-digit",
                                           timeZone: "UTC" }).format(new Date(time));
  }

  function el(name, attrs, parent) {
    var node = document.createElementNS(SVG, name);
    Object.keys(attrs || {}).forEach(function (k) { node.setAttribute(k, attrs[k]); });
    if (parent) parent.appendChild(node);
    return node;
  }

  function parse(series) {
    return series.map(function (p) { return { t: Date.parse(p[0] + "T00:00:00Z"), v: p[1] }; });
  }

  function today() {
    var now = new Date();
    return Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
  }

  function median(values) {
    var s = values.slice().sort(function (a, b) { return a - b; });
    var m = Math.floor(s.length / 2);
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  }

  /* Round steps for an axis; never fewer than three labels, or the range cannot be read (DR-15: one "6"). */
  function niceTicks(low, high, count) {
    var span = high - low || Math.abs(high) || 1;
    var step = Math.pow(10, Math.floor(Math.log10(span / count)));
    [1, 2, 2.5, 5, 10].some(function (f) { if (span / (step * f) <= count) { step *= f; return true; } return false; });
    var ticks = [];
    for (var round = 0; round < 4; round++) {
      ticks = [];
      for (var v = Math.ceil(low / step) * step; v <= high + step * 1e-9; v += step) ticks.push(+v.toFixed(10));
      if (ticks.length >= 3) break;
      step /= [2, 2.5, 2, 2][round];  // 10 -> 5 -> 2 -> 1
    }
    return ticks;
  }

  function tickDecimals(ticks) {
    return Math.max(0, Math.min(2, -Math.floor(Math.log10((ticks[1] - ticks[0]) || 1))));
  }

  function i18n() {  // all texts of the page's [data-i18n] elements together
    var texts = {};
    document.querySelectorAll("[data-i18n]").forEach(function (n) { Object.assign(texts, n.dataset); });
    return texts;
  }

  /* --- How a value reads ----------------------------------------------------------------------
     ``meta``: {unit, decimals, clock: "min"|"h" (a time of day in minutes or hours since midnight),
     duration: 1|60 (minutes per stored unit)}. Durations as people say them (request, 2026-12-08: "450 min" is
     no sleep need): "45 min", "7 h 30 min"; times of day as "6:40". */

  function clockText(v, clock) {
    var minutes = Math.round(clock === "h" ? v * 60 : v);
    minutes = ((minutes % 1440) + 1440) % 1440;
    return Math.floor(minutes / 60) + ":" + String(minutes % 60).padStart(2, "0");
  }

  function minutesText(minutes, sign) {
    var lead = minutes < 0 ? "−" : (sign && minutes > 0 ? "+" : ""), size = Math.abs(minutes);
    if (Math.round(size) < 60) return lead + number(size, size < 10 && size !== Math.round(size) ? 1 : 0) + " min";
    var whole = Math.round(size), h = Math.floor(whole / 60), m = whole % 60;
    return lead + h + " h" + (m ? " " + m + " min" : "");
  }

  function factor(meta) { return meta.clock ? (meta.clock === "h" ? 60 : 1) : (meta.duration || 1); }

  /* The value with its unit; ``sign``: a change ("+12 min"), never a time of day. */
  function amount(v, meta, decimals, sign) {
    if (meta.clock && !sign) return clockText(v, meta.clock);
    if (meta.clock || meta.duration) return minutesText(v * factor(meta), sign);
    var d = decimals === undefined ? meta.decimals : decimals;
    return (sign && v > 0 ? "+" : "") + number(v, d) + (meta.unit ? " " + meta.unit : "");
  }

  /* Without the unit where a table head names it; durations and times keep their own. */
  function bare(v, meta, decimals) {
    if (meta.clock || meta.duration) return amount(v, meta);
    return number(v, decimals === undefined ? meta.decimals : decimals);
  }

  /* The unit after a name ("Sleep need (min)"): none for times of day and durations, their numbers say it. */
  function unitAfter(meta) { return meta.clock || meta.duration ? "" : (meta.unit || ""); }

  /* Steps of an axis: round numbers, for times and durations whole minutes, quarters and hours. */
  function ticksFor(low, high, count, meta) {
    meta = meta || {};
    if (!meta.clock && !meta.duration) return niceTicks(low, high, count);
    var f = factor(meta), lo = low * f, hi = high * f, span = (hi - lo) || 60, step = 720;
    [1, 2, 5, 10, 15, 20, 30, 60, 120, 180, 240, 360, 720].some(function (s) {
      if (span / s <= count) { step = s; return true; } return false;
    });
    var ticks = [];
    for (var t = Math.ceil(lo / step - 1e-9) * step; t <= hi + 1e-9; t += step) ticks.push(t / f);
    if (ticks.length < 2) ticks = [Math.floor(lo / step) * step / f, Math.ceil(hi / step) * step / f];
    return ticks;
  }

  /* A label of the value axis: short, so it fits left of the chart ("7:30 h", "45 min", "6:40"). */
  function tickText(v, meta, ticks) {
    meta = meta || {};
    if (meta.clock) return clockText(v, meta.clock);
    if (meta.duration) {
      var top = Math.max.apply(null, ticks.map(function (t) { return Math.abs(t * meta.duration); }));
      var minutes = Math.round(v * meta.duration);
      if (top < 60) return number(minutes, 0) + " min";
      var size = Math.abs(minutes), sign = minutes < 0 ? "−" : "";
      return sign + Math.floor(size / 60) + (size % 60 ? ":" + String(size % 60).padStart(2, "0") : "") + " h";
    }
    return number(v, tickDecimals(ticks));
  }

  /* --- The value axis as the person wants it (request, 2026-12-08; ADR-0120) ------------------------
     Per value (its code) a lower and upper end and how finely the axis is divided, kept in the account
     so it holds on every device: the page brings them (#axis-setup), changes go back shortly after
     typing. Empty means "as kindly chooses". */

  var DIVISIONS = { coarse: 3, normal: 4, fine: 7, finer: 11 };
  var OLD_KEY = "kindly-axis";  // v0.9.7 kept the axes on the device only
  var axisState = null, pending = {}, sendTimer = null;

  function axisSetup() {
    if (axisState) return axisState;
    var node = document.getElementById("axis-setup");
    try { axisState = node ? JSON.parse(node.textContent) : null; } catch (e) { axisState = null; }
    axisState = axisState || { axes: {}, url: null, csrf: "" };
    axisState.axes = axisState.axes || {};
    if (axisState.url) {  // what this device kept before moves into the account, once
      var old = null;
      try { old = JSON.parse(window.localStorage.getItem(OLD_KEY) || "null"); } catch (e) { old = null; }
      if (old && typeof old === "object") {
        Object.keys(old).forEach(function (k) {
          if (!axisState.axes[k]) { axisState.axes[k] = old[k]; pending[k] = old[k]; }
        });
        try { window.localStorage.removeItem(OLD_KEY); } catch (e) { /* nothing to clear */ }
        if (Object.keys(pending).length) sendAxes(false);
      }
    }
    return axisState;
  }

  function sendAxes(leaving) {
    clearTimeout(sendTimer);
    var setup = axisSetup(), body = pending;
    if (!setup.url || !Object.keys(body).length) return;
    pending = {};
    fetch(setup.url, { method: "POST", credentials: "same-origin", keepalive: Boolean(leaving),
                       headers: { "Content-Type": "application/json", "X-CSRFToken": setup.csrf },
                       body: JSON.stringify({ axes: body }) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); })
      .catch(function () { Object.keys(body).forEach(function (k) { if (!(k in pending)) pending[k] = body[k]; }); });
  }
  window.addEventListener("pagehide", function () { sendAxes(true); });

  function axisFor(code) { return (code && axisSetup().axes[code]) || {}; }

  function axisSave(code, setting) {
    var setup = axisSetup(), kept = {};
    Object.keys(setting).forEach(function (k) { if (setting[k] !== null && setting[k] !== "" && setting[k] !== undefined) kept[k] = setting[k]; });
    if (Object.keys(kept).length) setup.axes[code] = kept; else delete setup.axes[code];
    pending[code] = kept;
    clearTimeout(sendTimer);
    sendTimer = setTimeout(function () { sendAxes(false); }, 800);
  }

  /* The range and steps of one value axis: kindly's choice unless the person set one. */
  function axisRange(low, high, count, meta, setting) {
    setting = setting || {};
    var count2 = DIVISIONS[setting.div] || count;
    if (typeof setting.low === "number") low = setting.low;
    if (typeof setting.high === "number") high = setting.high;
    if (high <= low) high = low + (Math.abs(low) || 1);
    var ticks = ticksFor(low, high, count2, meta);
    var fixedLow = typeof setting.low === "number", fixedHigh = typeof setting.high === "number";
    ticks = ticks.filter(function (t) { return (!fixedLow || t >= low - 1e-9) && (!fixedHigh || t <= high + 1e-9); });
    if (!fixedLow && ticks.length) low = Math.min(low, ticks[0]);
    if (!fixedHigh && ticks.length) high = Math.max(high, ticks[ticks.length - 1]);
    return { low: low, high: high, ticks: ticks };
  }

  /* A value as typed into the axis fields: "7:30" for a time of day or hours and minutes, else a number
     in the unit the axis shows (minutes for durations under an hour, hours above). */
  function parseAxis(text, meta) {
    text = String(text || "").trim().replace(",", ".");
    if (!text) return null;
    var f = factor(meta);
    var hm = /^(-?\d{1,3}):(\d{1,2})$/.exec(text);
    if (hm) {
      var minutes = Math.abs(+hm[1]) * 60 + +hm[2];
      return (hm[1].charAt(0) === "-" ? -minutes : minutes) / f;
    }
    var n = parseFloat(text);
    if (isNaN(n)) return null;
    if (meta.duration && /h\s*$/.test(text)) return n * 60 / f;
    return meta.clock ? n * 60 / f : n;  // a time of day typed as "22": 22:00
  }

  function axisInputText(v, meta) {
    if (typeof v !== "number") return "";
    if (meta.clock) return clockText(v, meta.clock);
    if (meta.duration) {
      var minutes = Math.round(v * meta.duration);
      return Math.abs(minutes) >= 60 ? (minutes < 0 ? "-" : "") + Math.floor(Math.abs(minutes) / 60) + ":" +
        String(Math.abs(minutes) % 60).padStart(2, "0") : String(minutes);
    }
    return String(+v.toFixed(Math.max(0, meta.decimals || 0) + 2));
  }

  /* The control: a closed "Axis" panel above the chart. ``values``: [{code, name, meta}]; ``changed`` redraws. */
  function axisControl(box, values, changed) {
    var t = i18n();
    var details = document.createElement("details");
    details.className = "axis-control";
    var summary = document.createElement("summary");
    summary.textContent = t.axisTitle || "Axis";
    details.appendChild(summary);
    var panel = document.createElement("div");
    panel.className = "axis-panel";
    details.appendChild(panel);
    var timer = null;
    var store = function () { clearTimeout(timer); timer = setTimeout(changed, 250); };
    values.forEach(function (v, i) {
      var setting = Object.assign({}, axisFor(v.code));
      var group = document.createElement("fieldset");
      group.className = "axis-group";
      var legend = document.createElement("legend");
      legend.textContent = v.name;
      if (values.length === 1) legend.className = "visually-hidden";
      group.appendChild(legend);
      var hint = v.meta.clock ? (t.axisHintClock || "") : (v.meta.duration === 60 ? (t.axisHintHours || "") : (v.meta.duration ? (t.axisHintDuration || "") : (v.meta.unit || "")));
      var field = function (key, label) {
        var wrap = document.createElement("label");
        wrap.className = "axis-field";
        wrap.appendChild(document.createTextNode(label + " "));
        var input = document.createElement("input");
        input.type = "text";
        input.inputMode = v.meta.clock || v.meta.duration ? "text" : "decimal";
        input.size = 6;
        input.placeholder = "auto";
        input.value = axisInputText(setting[key], v.meta);
        input.setAttribute("aria-describedby", "axis-hint-" + i + "-" + (v.code || "").replace(/[^a-z0-9]/gi, ""));
        input.addEventListener("input", function () {
          var value = parseAxis(input.value, v.meta);
          input.setAttribute("aria-invalid", String(input.value.trim() !== "" && value === null));
          setting[key] = value;
          axisSave(v.code, setting);
          store();
        });
        wrap.appendChild(input);
        group.appendChild(wrap);
        return input;
      };
      var lowInput = field("low", t.axisFrom || "From");
      var highInput = field("high", t.axisTo || "To");
      var div = document.createElement("label");
      div.className = "axis-field";
      div.appendChild(document.createTextNode((t.axisSteps || "Steps") + " "));
      var select = document.createElement("select");
      [["", t.axisAuto || "auto"], ["coarse", t.axisCoarse || "coarse"], ["fine", t.axisFine || "fine"],
       ["finer", t.axisFiner || "very fine"]].forEach(function (o) {
        var option = document.createElement("option");
        option.value = o[0]; option.textContent = o[1];
        if ((setting.div || "") === o[0]) option.selected = true;
        select.appendChild(option);
      });
      select.addEventListener("change", function () { setting.div = select.value; axisSave(v.code, setting); changed(); });
      div.appendChild(select);
      group.appendChild(div);
      var note = document.createElement("small");
      note.className = "muted axis-hint";
      note.id = "axis-hint-" + i + "-" + (v.code || "").replace(/[^a-z0-9]/gi, "");
      note.textContent = hint;
      group.appendChild(note);
      var reset = document.createElement("button");
      reset.type = "button";
      reset.className = "button-secondary button-small";
      reset.textContent = t.axisReset || "Reset";
      reset.addEventListener("click", function () {
        setting = {}; axisSave(v.code, setting);
        lowInput.value = ""; highInput.value = ""; select.value = "";
        lowInput.removeAttribute("aria-invalid"); highInput.removeAttribute("aria-invalid");
        changed();
      });
      group.appendChild(reset);
      panel.appendChild(group);
    });
    box.appendChild(details);
    return details;
  }

  /* A line through the points, broken where more than `gap` days are missing. */
  function linePath(points, x, y, gap) {
    var d = "";
    points.forEach(function (p, i) {
      var jump = i === 0 || (p.t - points[i - 1].t) / DAY > gap;
      d += (jump ? "M" : "L") + x(p.t).toFixed(1) + "," + y(p.v).toFixed(1);
    });
    return d;
  }

  function rolling(points, days) {
    return points.map(function (p) {
      var window = points.filter(function (q) { return q.t <= p.t && q.t > p.t - days * DAY; });
      return window.length >= Math.ceil(days / 2) ? { t: p.t, v: window.reduce(function (a, q) { return a + q.v; }, 0) / window.length } : null;
    }).filter(Boolean);
  }

  /* Month labels (or three dates for short periods) along the bottom. */
  function timeAxis(svg, x, start, end, w, h, m) {
    var span = (end - start) / DAY, step = span > 200 ? 2 : 1;
    if (span > 45) {
      var cursor = new Date(start), months = 0;
      cursor.setUTCDate(1); cursor.setUTCMonth(cursor.getUTCMonth() + 1);
      if (span > 800) step = Math.ceil(span / 365) * 2;
      while (cursor.getTime() < end) {
        if (months++ % step === 0) {
          var tx = x(cursor.getTime());
          el("line", { x1: tx, x2: tx, y1: h - m.bottom, y2: h - m.bottom + 4, class: "chart-grid" }, svg);
          var mt = el("text", { x: tx, y: h - 8, "text-anchor": "middle", class: "chart-axis" }, svg);
          mt.textContent = new Intl.DateTimeFormat(lang, { month: "short", year: "2-digit", timeZone: "UTC" }).format(cursor);
        }
        cursor.setUTCMonth(cursor.getUTCMonth() + 1);
      }
    } else if (span <= 4) {  /* one or two days: a single date in the middle, not three on top of each other (DR-15) */
      var only = el("text", { x: x(start + (end - start) / 2), y: h - 8, "text-anchor": "middle", class: "chart-axis" }, svg);
      only.textContent = dateText(start + (end - start) / 2);
    } else {
      [start + DAY, start + (end - start) / 2, end - DAY].forEach(function (t, i) {
        var dt = el("text", { x: x(t), y: h - 8, "text-anchor": ["start", "middle", "end"][i], class: "chart-axis" }, svg);
        dt.textContent = dateText(t);
      });
    }
    el("line", { x1: m.left, x2: w - m.right, y1: h - m.bottom, y2: h - m.bottom, class: "chart-baseline" }, svg);
  }

  var tooltip = null;

  function showTooltip(lines, clientX, clientY) {
    tooltip = tooltip || document.querySelector("[data-tooltip]");
    if (!tooltip) return;
    tooltip.textContent = "";
    lines.forEach(function (line, i) {
      var row = document.createElement("div");
      row.className = line.className || (i === 0 ? "tt-value" : "tt-label");
      if (line.key) {
        var key = document.createElement("span");
        key.className = "tt-key tt-key--" + line.key;
        row.appendChild(key);
      }
      row.appendChild(document.createTextNode(line.text));
      tooltip.appendChild(row);
    });
    tooltip.hidden = false;
    var box = tooltip.getBoundingClientRect();
    var left = Math.min(window.innerWidth - box.width - 8, clientX + 14);
    var top = clientY - box.height - 12 < 8 ? clientY + 16 : clientY - box.height - 12;
    tooltip.style.left = left + window.scrollX + "px";
    tooltip.style.top = top + window.scrollY + "px";
  }

  function hideTooltip() {
    tooltip = tooltip || document.querySelector("[data-tooltip]");
    if (tooltip) tooltip.hidden = true;
  }

  window.kindlyChart = {
    DAY: DAY, lang: lang, number: number, dateText: dateText, el: el, parse: parse, today: today, median: median,
    niceTicks: niceTicks, tickDecimals: tickDecimals, clockText: clockText, minutesText: minutesText, amount: amount,
    bare: bare, unitAfter: unitAfter, ticksFor: ticksFor, tickText: tickText, axisFor: axisFor, axisRange: axisRange,
    axisControl: axisControl, linePath: linePath, rolling: rolling, timeAxis: timeAxis,
    showTooltip: showTooltip, hideTooltip: hideTooltip,
    i18n: i18n
  };
})();
