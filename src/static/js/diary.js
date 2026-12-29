/*
 * Sliders of the diary (ADR-0041). A slider always has a value; a rating
 * the person did not give must not count. So each slider starts "not set"
 * (faint, the value shows "–") and its hidden field says whether the
 * person touched it. Only touched sliders are stored; "reset" takes it back.
 */
(function () {
  "use strict";
  document.querySelectorAll("[data-scale]").forEach(function (box) {
    var range = box.querySelector("input[type=range]");
    var set = box.querySelector("input[type=hidden]");
    var out = box.querySelector("output");
    var reset = box.querySelector("[data-unset]");
    var unsetText = reset ? reset.textContent.trim() : "–";
    /* examples per step (mind/anchors.py); one colour for every step (ADR-0110) */
    var data = box.querySelector('script[type="application/json"]');
    var examples = data ? JSON.parse(data.textContent) : {};
    var example = box.querySelector("[data-example]");
    var hint = example ? example.textContent : "";
    var nothing = box.dataset.nothing || unsetText;
    function mark(on) {
      var step = String(Math.round(parseInt(range.value, 10) / 5) * 5);
      box.classList.toggle("is-set", on);
      range.style.setProperty("--fill", range.value + "%");
      if (example) example.textContent = on ? (examples[step] || "") : hint;
      range.classList.toggle("is-unset", !on);
      set.value = on ? "1" : "";
      out.textContent = on ? range.value : nothing;
      /* what a screen reader says: the value on its 0-100 scale, or that nothing is given */
      range.setAttribute("aria-valuetext", on ? range.value + " / 100" : nothing);
      if (reset) reset.hidden = !on;
    }
    /* a value kindly put back after an error is no touch: the slider keeps its own "set" state (UXP-01) */
    range.addEventListener("input", function (e) { mark(e.kindlyRestore ? set.value === "1" : true); });
    range.addEventListener("pointerdown", function () { mark(true); });
    if (reset) reset.addEventListener("click", function () { mark(false); });
    mark(set.value === "1");
  });
})();
