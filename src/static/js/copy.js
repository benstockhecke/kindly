/* "Copy" buttons (UXP-14): put the text of the element named in data-copy on the clipboard and say so. */
(function () {
  "use strict";
  document.addEventListener("click", function (event) {
    var button = event.target.closest("button[data-copy]");
    if (!button) return;
    var source = document.querySelector(button.dataset.copy);
    if (!source || !navigator.clipboard) return;
    var text = source.value !== undefined ? source.value : source.textContent.trim();
    navigator.clipboard.writeText(text).then(function () {
      var done = button.dataset.copied, before = button.textContent;
      button.textContent = done;
      setTimeout(function () { button.textContent = before; }, 2500);
    });
  });
})();
