// A row of tabs that scrolls sideways when it is too narrow (DR-06): bring the
// current tab into view, and fade the edge only while there is more to the side.
(function () {
  for (const nav of document.querySelectorAll(".hub-tabs, .sub-tabs, nav.tabs")) {
    const current = nav.querySelector('[aria-current="page"]');
    if (current && nav.scrollWidth > nav.clientWidth) {
      nav.scrollLeft = current.offsetLeft - (nav.clientWidth - current.offsetWidth) / 2;
    }
    const mark = () => {
      nav.classList.toggle("more-right", nav.scrollLeft + nav.clientWidth < nav.scrollWidth - 4);
      nav.classList.toggle("more-left", nav.scrollLeft > 4);
    };
    mark();
    nav.addEventListener("scroll", mark, { passive: true });
    window.addEventListener("resize", mark);
  }
})();

// Areas that close each other (details with the same name); for browsers
// that do not know the name attribute yet.
document.addEventListener("toggle", (event) => {
  const opened = event.target;
  if (!(opened instanceof HTMLDetailsElement) || !opened.open || !opened.getAttribute("name")) return;
  for (const other of document.querySelectorAll(`details[name="${opened.getAttribute("name")}"]`)) {
    if (other !== opened && other.open) other.open = false;
  }
}, true);
