/* Muscle soreness body map (ADR-0081): a tap on a muscle group steps
   through none, light, clear and strong. The selects in "As a list" hold
   the values (and work without this script); the map only mirrors them. */
(function () {
  "use strict";
  function setup(form) {
    function select(key) { return form.querySelector('[data-muscle-select="' + key + '"]'); }
    function paint(key) {
      var sel = select(key);
      if (!sel) return;
      var level = parseInt(sel.value, 10) || 0;
      var name = sel.options[sel.selectedIndex].text;
      form.querySelectorAll('[data-muscle="' + key + '"]').forEach(function (g) {
        g.classList.remove("bm-l0", "bm-l1", "bm-l2", "bm-l3");
        g.classList.add("bm-l" + level);
        var label = g.querySelector("title");
        g.setAttribute("aria-label", (label ? label.textContent : key) + ": " + name);
      });
    }
    function step(key) {
      var sel = select(key);
      if (!sel) return;
      sel.selectedIndex = (sel.selectedIndex + 1) % sel.options.length;
      paint(key);
    }
    form.querySelectorAll("[data-muscle]").forEach(function (g) {
      g.addEventListener("click", function () { step(g.dataset.muscle); });
      g.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); step(g.dataset.muscle); }
      });
    });
    form.querySelectorAll("[data-muscle-select]").forEach(function (sel) {
      sel.addEventListener("change", function () { paint(sel.dataset.muscleSelect); });
    });
  }
  document.querySelectorAll("[data-soreness]").forEach(setup);
})();
