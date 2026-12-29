/* An announcement as a window (ADR-0146): modal, so that it is read before the page; closed with "Understood".
   Without script the dialog is shown open in the page. No inline handlers (CSP). */
(function () {
  "use strict";
  var dialog = document.querySelector("dialog[data-announcement-window]");
  if (!dialog || typeof dialog.showModal !== "function") return;
  dialog.close();
  dialog.showModal();
  /* Escape would only hide it until the next page; closing means "Understood" */
  dialog.addEventListener("cancel", function (event) { event.preventDefault(); });
})();
