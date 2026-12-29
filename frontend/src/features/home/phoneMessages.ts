// The texts of the start page on a phone: the order of the widgets and a widget's settings and removing it while customizing.
import { defineMessages } from "../../app/i18n";

export const phoneMessages = defineMessages({
  phoneOrder: { de: "Reihenfolge auf dem Handy" },
  phoneOrderHint: {
    de: {
      du: "Auf dem Handy stehen die Widgets untereinander. Hier legst du ihre Reihenfolge fest, unabhängig von der Anordnung auf dem großen Bildschirm.",
      sie: "Auf dem Handy stehen die Widgets untereinander. Hier legen Sie ihre Reihenfolge fest, unabhängig von der Anordnung auf dem großen Bildschirm.",
    },
  },
  phoneUp: { de: "{name} nach oben" },
  phoneDown: { de: "{name} nach unten" },
  removeNamed: { de: "{name} entfernen" },
  removeAsk: { de: "„{name}“ entfernen?" },
  keep: { de: "Behalten" },
  removeYes: { de: "Entfernen" },
  settingsNamed: { de: "Einstellungen von {name}" },
});
