// The menu page (ADR-0178): dragging a place by its handle, with finger, pen or mouse. The buttons of the page stay
// the way for keyboard and screen reader; this only adds to them. While dragging, the place stands where it would
// land; letting go sends the whole order in one form.
(function () {
  "use strict";
  var lists = Array.prototype.slice.call(document.querySelectorAll("[data-menu-list]"));
  var form = document.querySelector("[data-menu-order]");
  if (lists.length !== 2 || !form || !window.PointerEvent) return;
  var row = lists[0];
  var max = parseInt(row.getAttribute("data-max"), 10) || 5;
  var status = document.querySelector("[data-menu-status]");
  var hint = document.querySelector("[data-menu-hint]");
  if (hint) hint.hidden = false;

  function places(list) {
    return Array.prototype.filter.call(list.children, function (li) {
      return li.hasAttribute("data-key");
    });
  }
  function keys(list) {
    return places(list).map(function (li) {
      return li.getAttribute("data-key");
    });
  }
  function order() {
    return keys(lists[0]).join(",") + "|" + keys(lists[1]).join(",");
  }

  var drag = null; // {li, from, next, before}

  function fits(list) {
    if (list === drag.li.parentNode) return true;
    if (list === row) return places(row).length < max; // the row is full
    return places(row).length > 1; // one place always stays in the menu
  }

  function move(event) {
    if (!drag) return;
    event.preventDefault();
    var y = event.clientY;
    var list = null;
    lists.forEach(function (candidate) {
      var box = candidate.getBoundingClientRect();
      if (y >= box.top - 24 && y <= box.bottom + 24) list = list || candidate;
    });
    if (!list) return;
    if (!fits(list)) {
      if (status && list === row) status.textContent = status.getAttribute("data-full");
      return;
    }
    var target = null;
    places(list).some(function (li) {
      if (li === drag.li) return false;
      var box = li.getBoundingClientRect();
      if (y < box.top + box.height / 2) {
        target = li;
        return true;
      }
      return false;
    });
    if (target) {
      if (drag.li.nextElementSibling !== target || drag.li.parentNode !== list) list.insertBefore(drag.li, target);
    } else {
      var last = places(list).pop();
      if (last !== drag.li) list.insertBefore(drag.li, last ? last.nextSibling : list.firstChild);
    }
  }

  function end(event, cancelled) {
    if (!drag) return;
    var done = drag;
    drag = null;
    done.li.classList.remove("is-dragging");
    document.body.classList.remove("menu-dragging");
    if (cancelled) {
      done.from.insertBefore(done.li, done.next);
      return;
    }
    if (order() === done.before) return;
    form.elements.row.value = keys(lists[0]).join(",");
    form.elements.rest.value = keys(lists[1]).join(",");
    form.submit();
  }

  Array.prototype.forEach.call(document.querySelectorAll("[data-menu-grip]"), function (grip) {
    grip.hidden = false;
    grip.addEventListener("pointerdown", function (event) {
      if (event.button) return;
      var li = grip.closest("li");
      drag = { li: li, from: li.parentNode, next: li.nextSibling, before: order() };
      li.classList.add("is-dragging");
      document.body.classList.add("menu-dragging");
      grip.setPointerCapture(event.pointerId);
      event.preventDefault();
    });
    grip.addEventListener("pointermove", move);
    grip.addEventListener("pointerup", function (event) {
      end(event, false);
    });
    grip.addEventListener("pointercancel", function (event) {
      end(event, true);
    });
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && drag) end(event, true);
  });
})();
