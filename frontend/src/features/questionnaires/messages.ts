// The texts of the questionnaires. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Fragebögen" },
  lead: {
    de: "Kurze, wissenschaftlich geprüfte Fragebögen, wie Therapeuten und Ärztinnen sie nutzen. Ab und zu ausgefüllt, zeigen sie, wie sich etwas verändert. Sie sind keine Diagnose.",
  },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  lastBand: { de: "Zuletzt am {date}: {score} Punkte ({band})." },
  last: { de: "Zuletzt am {date}: {score} Punkte." },
  course: { de: "Verlauf" },
  notYet: { de: "Noch nicht ausgefüllt." },
  fill: { de: "Ausfüllen" },
  remindMe: { de: "Erinnern" },
  never: { de: "nie" },
  everyDays: { de: "alle {d} Tage" },
  save: { de: "Speichern" },
  days: { de: "Tage" },
  done: { de: "Fertig" },
  points: { de: "Punkte" },
  noDiagnosis: {
    de: {
      du: "Ein Fragebogen ist keine Diagnose. Er zeigt, wie es dir in dem erfragten Zeitraum ging, und macht Veränderungen über die Zeit sichtbar.",
      sie: "Ein Fragebogen ist keine Diagnose. Er zeigt, wie es Ihnen in dem erfragten Zeitraum ging, und macht Veränderungen über die Zeit sichtbar.",
    },
  },
  day: { de: "Tag" },
  range: { de: "Bereich" },
  lastAnswers: {
    de: { du: "Deine Antworten beim letzten Mal", sie: "Ihre Antworten beim letzten Mal" },
  },
  again: { de: "Erneut ausfüllen" },
});
