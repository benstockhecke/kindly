// The texts of "Today at a glance". Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Heute auf einen Blick" },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  yourDay: {
    de: { du: "Dein Tag", sie: "Ihr Tag" },
  },
  nothingPlanned: { de: "Für heute ist nichts geplant." },
  tasks: { de: "Aufgaben" },
  calendar: { de: "Kalender" },
  diary: { de: "Tagebuch" },
  medsToday: { de: "Medikamente heute" },
  noteIntake: { de: "Einnahme notieren" },
  enterMeds: {
    de: { du: "Deine Medikamente eintragen", sie: "Ihre Medikamente eintragen" },
  },
  twoWeeks: { de: "Die letzten zwei Wochen" },
  day: { de: "Tag" },
  taken: { de: "Genommen" },
  sleep: { de: "Schlaf" },
  resting: { de: "Ruhepuls" },
  mood: { de: "Stimmung" },
  sideBySide: {
    de: {
      du: "Nebeneinander, ohne Bewertung. Ob und wie ein Medikament wirkt, besprichst du mit deiner Ärztin.",
      sie: "Nebeneinander, ohne Bewertung. Ob und wie ein Medikament wirkt, besprechen Sie mit Ihrer Ärztin.",
    },
  },
  withWithout: { de: "Tage mit und ohne Einnahme" },
  noAssessment: {
    de: "Mittelwerte an Tagen mit Einnahme / ohne. Zwischen solchen Tagen unterscheidet sich vieles; das ist keine Bewertung des Medikaments.",
  },
  scrollable: { de: "Verschiebbare Tabelle" },
});
