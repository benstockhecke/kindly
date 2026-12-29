/* The profile menu, "More" and the topic switch close with Escape, when the focus leaves them and on a click
   elsewhere (B11): open, they lie over the content. */
(function () {
  "use strict";
  var menus = document.querySelectorAll("details.profile-menu, details.tabbar-more, details.main-more, details.help-menu, details.topic-switch-menu, details.more-links");
  menus.forEach(function (menu) {
    menu.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && menu.open) { menu.open = false; menu.querySelector("summary").focus(); }
    });
    menu.addEventListener("focusout", function (e) {
      if (menu.open && e.relatedTarget && !menu.contains(e.relatedTarget)) menu.open = false;
    });
  });
  document.addEventListener("click", function (e) {
    menus.forEach(function (menu) { if (menu.open && !menu.contains(e.target)) menu.open = false; });
  });
})();
