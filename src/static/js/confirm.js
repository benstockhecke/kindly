/* Destructive actions are asked once more (ADR-0059); no inline handlers (CSP). */
(function () {
  "use strict";
  var question = document.body.dataset.confirm || "Really?";
  document.addEventListener("click", function (event) {
    var button = event.target.closest('button[value="delete"], button[value="remove"], button.button-danger, button[data-ask]');
    if (button && !window.confirm(button.dataset.confirm || question)) event.preventDefault();
  });
})();

/* Success messages ("Signed in as …", "Saved.") fade out after a while (ADR-0071);
   errors and warnings stay until the next page. */
(function () {
  var shown = document.querySelectorAll(".message-success");
  if (!shown.length) return;
  /* after a jump to the saved section, the confirmation gets the focus, so it is seen and heard (UXP-06) */
  var list = shown[0].parentNode;
  if (location.hash && list && !document.querySelector('.messages [role="alert"]')) {
    list.setAttribute("tabindex", "-1");
    list.focus({ preventScroll: true });
  }
  setTimeout(function () {
    shown.forEach(function (item) {
      item.classList.add("message--leaving");
      setTimeout(function () {
        var list = item.parentNode;
        item.remove();
        if (list && !list.children.length) list.remove();
      }, 400);
    });
  }, 6000);
})();
