/* "Show" next to every password field (usability review 2026-12-06): typing
   a password on a phone without seeing it is a common cause of failed
   sign-ins. The texts come from data attributes on <body>. */
(function () {
  "use strict";
  var show = document.body.dataset.showPassword || "Show", hide = document.body.dataset.hidePassword || "Hide";
  document.querySelectorAll('input[type="password"]').forEach(function (input) {
    var button = document.createElement("button");
    button.type = "button";
    button.className = "password-toggle link-button";
    button.textContent = show;
    button.setAttribute("aria-pressed", "false");
    if (input.id) button.setAttribute("aria-controls", input.id);
    button.addEventListener("click", function () {
      var visible = input.type === "password";
      input.type = visible ? "text" : "password";
      button.textContent = visible ? hide : show;
      button.setAttribute("aria-pressed", visible ? "true" : "false");
      input.focus();
    });
    input.insertAdjacentElement("afterend", button);
  });
})();
