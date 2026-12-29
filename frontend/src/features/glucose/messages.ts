// The texts of the glucose course. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Glukoseverlauf" },
  lead: {
    de: {
      du: "Deine Glukose vom Sensor neben Schlaf, Training und Mahlzeiten. Eine Anzeige deiner eigenen Werte: keine Hinweise zu Insulin oder Korrekturen, keine Warnungen, keine Vorhersagen. Über die Behandlung entscheidet dein Diabetesteam.",
      sie: "Ihre Glukose vom Sensor neben Schlaf, Training und Mahlzeiten. Eine Anzeige Ihrer eigenen Werte: keine Hinweise zu Insulin oder Korrekturen, keine Warnungen, keine Vorhersagen. Über die Behandlung entscheidet Ihr Diabetesteam.",
    },
  },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  twoWeeks: { de: "Die letzten zwei Wochen" },
  day: { de: "Tag" },
  mean: { de: "Mittelwert" },
  lowHigh: { de: "Niedrigster–höchster" },
  inRange: {
    de: { du: "In deinem Bereich", sie: "In Ihrem Bereich" },
  },
  sleep: { de: "Schlaf" },
  training: { de: "Training" },
  energy: { de: "Gegessen" },
  ownRange: {
    de: { du: "Dein eigener Zielbereich", sie: "Ihr eigener Zielbereich" },
  },
  rangeHint: {
    de: {
      du: "Wie von dir oder deinem Diabetesteam festgelegt. {brand} schlägt keinen Bereich vor; es zählt nur den Anteil der Werte darin.",
      sie: "Wie von Ihnen oder Ihrem Diabetesteam festgelegt. {brand} schlägt keinen Bereich vor; es zählt nur den Anteil der Werte darin.",
    },
  },
  from: { de: "von (mg/dL)" },
  to: { de: "bis (mg/dL)" },
  save: { de: "Speichern" },
  connect: { de: "Dexcom verbinden oder den LibreView-Export hochladen" },
  scrollable: { de: "Verschiebbare Tabelle" },
});
