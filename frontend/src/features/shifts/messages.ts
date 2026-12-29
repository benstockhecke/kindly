// The texts of the shift plan. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Schichtplan" },
  lead: {
    de: {
      du: "Deine Schichten je Tag. Dein Schlaf und die Analysen berücksichtigen dann die Schichtart.",
      sie: "Ihre Schichten je Tag. Ihr Schlaf und die Analysen berücksichtigen dann die Schichtart.",
    },
  },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  threeWeeks: { de: "Drei Wochen" },
  fromCalendar: {
    de: { du: "aus deinem Kalender", sie: "aus Ihrem Kalender" },
  },
  save: { de: "Speichern" },
  rotation: { de: "Rhythmus eintragen" },
  pattern: { de: "Rhythmus (F früh, S spät, N nachts, - frei)" },
  from: { de: "Von" },
  weeks: { de: "Für wie viele Wochen" },
  fillIn: { de: "Eintragen" },
  perShift: { de: "Schlaf und Tageslicht je Schichtart" },
  shift: { de: "Schicht" },
  days: { de: "Tage" },
  sleepAfter: { de: "Schlaf danach" },
  sunshine: { de: "Sonnenschein (Wetter)" },
  means: {
    de: {
      du: "Mittelwerte der letzten vier Monate. Sonnenschein ist das Wetter an deinem Ort, ein Hinweis auf das Tageslicht an solchen Tagen.",
      sie: "Mittelwerte der letzten vier Monate. Sonnenschein ist das Wetter an Ihrem Ort, ein Hinweis auf das Tageslicht an solchen Tagen.",
    },
  },
  scrollable: { de: "Verschiebbare Tabelle" },
});
