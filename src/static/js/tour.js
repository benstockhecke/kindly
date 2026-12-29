/* The interactive introduction (modules/tour.py, ADR-0193): shows the steps the server names one after
   another, each in a small dialog next to what it is about. The first visible target of a step is marked (the
   menu differs between phone and laptop); without one the step stands in the middle, an optional one is left
   out. Keys: Escape ends it, the arrows go on and back. Ending it early leads to the last step, which says where
   to find the tour again. Ending it or reaching its end is noted on the server, so it comes once. Nothing of the page is changed, and nothing but "seen" is sent. */
(function () {
  "use strict";
  var data = document.getElementById("tour-steps");
  var root = document.getElementById("tour");
  if (!data || !root) return;
  var tour = JSON.parse(data.textContent);
  var steps = tour.steps || [];
  var labels = tour.labels || {};
  if (!steps.length) return;

  function visible(el) {
    return !!el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== "hidden";
  }
  function target(step) {
    var selectors = step.targets || [];
    for (var i = 0; i < selectors.length; i++) {
      var found = document.querySelectorAll(selectors[i]);
      for (var j = 0; j < found.length; j++) if (visible(found[j])) return found[j];
    }
    return null;
  }
  function anchored() {
    if (!tour.anchor) return true;
    return Array.prototype.some.call(document.querySelectorAll(tour.anchor), visible);
  }

  var at = -1;
  var closing = false;  /* ended early: only the last step is left */
  var noted = false;
  var shade, ring, card, count, title, text, back, next, skip, before;

  function build() {
    shade = document.createElement("div");
    shade.className = "tour-shade";
    ring = document.createElement("div");
    ring.className = "tour-ring";
    ring.hidden = true;
    card = document.createElement("div");
    card.className = "tour-card";
    card.setAttribute("role", "dialog");
    card.setAttribute("aria-modal", "true");
    card.setAttribute("aria-labelledby", "tour-title");
    card.setAttribute("aria-describedby", "tour-text");
    count = document.createElement("p");
    count.className = "tour-count";
    title = document.createElement("h2");
    title.id = "tour-title";
    title.tabIndex = -1;
    text = document.createElement("p");
    text.id = "tour-text";
    var actions = document.createElement("div");
    actions.className = "tour-actions";
    skip = button(labels.skip, "button-secondary button-small tour-skip", leave);
    back = button(labels.back, "button-secondary", function () { go(-1); });
    next = button(labels.next, "button", function () { go(1); });
    var head = document.createElement("div");
    head.className = "tour-head";
    head.append(count, skip);
    actions.append(back, next);
    card.append(head, title, text, actions);
    document.body.append(shade, ring, card);
    document.addEventListener("keydown", keys, true);
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
  }
  function button(label, cls, act) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = cls;
    b.textContent = label;
    b.addEventListener("click", act);
    return b;
  }

  /* the step after this one in the direction of travel that can be shown; -1: none */
  function following(from, by) {
    for (var i = from + by; i >= 0 && i < steps.length; i += by) {
      if (!steps[i].optional || target(steps[i])) return i;
    }
    return -1;
  }
  function go(by) {
    if (closing && by < 0) return;
    var to = following(at, by);
    if (to < 0) { if (by > 0) end(); return; }
    show(to);
  }
  /* Ended before its end: the last step says where the tour is found again, then it closes (request, 2026-12-22. */
  function leave() {
    var last = steps.length - 1;
    if (at >= last) { end(); return; }
    closing = true;
    note();
    show(last);
  }

  var marked = null;
  function show(index) {
    at = index;
    var step = steps[at];
    marked = target(step);
    title.textContent = step.title;
    text.textContent = step.text;
    var shown = steps.filter(function (s) { return !s.optional || target(s); });
    count.textContent = (labels.count || "{n} / {m}")
      .replace("{n}", String(shown.indexOf(step) + 1)).replace("{m}", String(shown.length));
    var last = following(at, 1) < 0;
    count.hidden = closing;
    back.hidden = closing || following(at, -1) < 0;
    skip.hidden = last;  /* on the last step ending and finishing are the same */
    next.textContent = closing ? labels.understood : last ? labels.finish : labels.next;
    if (marked) marked.scrollIntoView({ block: "center", inline: "nearest" });
    place();
    title.focus({ preventScroll: true });
  }

  /* the ring around the target and the card next to it; on a narrow screen the card takes the edge away from it */
  function place() {
    if (at < 0) return;
    var width = document.documentElement.clientWidth;
    var height = window.innerHeight;
    card.classList.remove("tour-card--middle", "tour-card--top", "tour-card--bottom");
    if (!marked || !visible(marked)) {
      ring.hidden = true;
      shade.classList.add("tour-shade--dim");
      card.classList.add("tour-card--middle");
      card.style.removeProperty("--x");
      card.style.removeProperty("--y");
      return;
    }
    var box = marked.getBoundingClientRect();
    var pad = 6;
    shade.classList.remove("tour-shade--dim");
    ring.hidden = false;
    ring.style.setProperty("--x", box.left - pad + "px");
    ring.style.setProperty("--y", box.top - pad + "px");
    ring.style.setProperty("--w", box.width + 2 * pad + "px");
    ring.style.setProperty("--h", box.height + 2 * pad + "px");
    if (width < 560) {
      card.classList.add(box.top + box.height / 2 > height / 2 ? "tour-card--top" : "tour-card--bottom");
      card.style.removeProperty("--x");
      card.style.removeProperty("--y");
      return;
    }
    var size = card.getBoundingClientRect();
    var gap = 14;
    var x = Math.min(Math.max(box.left + box.width / 2 - size.width / 2, 12), width - size.width - 12);
    var below = box.bottom + gap;
    var y = below + size.height <= height - 12 ? below : Math.max(box.top - gap - size.height, 12);
    card.style.setProperty("--x", x + "px");
    card.style.setProperty("--y", y + "px");
  }

  function keys(event) {
    if (event.key === "Escape") { event.preventDefault(); leave(); return; }
    if (event.key === "ArrowRight") { event.preventDefault(); go(1); return; }
    if (event.key === "ArrowLeft") { event.preventDefault(); go(-1); return; }
    if (event.key !== "Tab") return;
    /* the focus stays in the card while the tour is open */
    var stops = [skip, back, next].filter(function (b) { return !b.hidden; });
    var here = stops.indexOf(document.activeElement);
    event.preventDefault();
    var to = event.shiftKey ? (here <= 0 ? stops.length - 1 : here - 1) : (here + 1) % stops.length;
    stops[to].focus();
  }

  /* tells the server once that the tour was seen */
  function note() {
    if (noted) return;
    noted = true;
    fetch(root.dataset.done, {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-CSRFToken": root.dataset.csrf },
    }).catch(function () { /* not noted: the tour comes once more, nothing is lost */ });
  }

  function end() {
    document.removeEventListener("keydown", keys, true);
    window.removeEventListener("resize", place);
    window.removeEventListener("scroll", place, true);
    shade.remove();
    ring.remove();
    card.remove();
    at = -1;
    if (before && document.contains(before)) before.focus();
    note();
    if (/[?&]tour=1/.test(location.search)) {
      var url = new URL(location.href);
      url.searchParams.delete("tour");
      history.replaceState(history.state, "", url);
    }
  }

  function start() {
    if (!anchored()) return;
    before = document.activeElement;
    build();
    show(0);
  }
  /* after the page has settled: the app draws the start page a moment after the shell */
  if (document.readyState === "complete") setTimeout(start, 600);
  else window.addEventListener("load", function () { setTimeout(start, 600); });
})();
