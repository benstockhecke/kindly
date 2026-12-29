/* The menu of the administration on narrow screens (ADR-0152): "Menu" opens and closes the list; Escape and a
   click elsewhere close it. Without scripts the link leads to the list (#admin-nav, :target). */
(function () {
  "use strict";
  var button = document.querySelector("[data-admin-menu]");
  var nav = document.getElementById("admin-nav");
  if (!button || !nav) return;
  function set(open) {
    nav.classList.toggle("is-open", open);
    button.setAttribute("aria-expanded", open ? "true" : "false");
  }
  button.addEventListener("click", function (e) {
    e.preventDefault();
    var open = !nav.classList.contains("is-open");
    set(open);
    if (open) { var first = nav.querySelector("a[aria-current]") || nav.querySelector("a"); if (first) first.focus(); }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && nav.classList.contains("is-open")) { set(false); button.focus(); }
  });
  document.addEventListener("click", function (e) {
    if (nav.classList.contains("is-open") && !nav.contains(e.target) && !button.contains(e.target)) set(false);
  });
})();
