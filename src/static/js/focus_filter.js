// The focus editor (ADR-0157, AP7): a text field that narrows the one list of values. Without JavaScript the list
// works as it is; the field stays hidden.
(function () {
  "use strict";
  var field = document.querySelector("[data-focus-filter]");
  var list = document.querySelector("[data-focus-list]");
  if (!field || !list) return;
  field.hidden = false;
  field.addEventListener("input", function () {
    var words = field.value.trim().toLowerCase();
    var first = null;
    list.querySelectorAll("optgroup").forEach(function (group) {
      var any = false;
      group.querySelectorAll("option").forEach(function (option) {
        var show = !words || option.textContent.toLowerCase().indexOf(words) !== -1;
        option.hidden = !show;
        option.disabled = !show;
        if (show) { any = true; if (!first) first = option; }
      });
      group.hidden = !any;
    });
    if (words && first) list.value = first.value;
  });
})();
