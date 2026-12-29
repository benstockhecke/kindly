// The texts of the headache diary. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Kopfschmerz-Tagebuch" },
  lead: {
    de: {
      du: "Notier jede Attacke, wenn sie vorbei ist, oder am nächsten Tag. Für deinen Überblick und für deinen Termin.",
      sie: "Notieren Sie jede Attacke, wenn sie vorbei ist, oder am nächsten Tag. Für Ihren Überblick und für Ihren Termin.",
    },
  },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  noteAttack: { de: "Attacke notieren" },
  noHeadacheToday: { de: "Heute keine Kopfschmerzen" },
  noHeadacheOn: { de: "Am {day} keine Kopfschmerzen" },
  whyFree: {
    de: "Auch Tage ohne Kopfschmerz zählen: Erst damit sehen die Analysen, was an Kopfschmerztagen anders ist.",
  },
  freeToday: { de: "Für heute notiert: keine Kopfschmerzen." },
  freeOn: { de: "Für den {day} notiert: keine Kopfschmerzen." },
  takeBack: { de: "Zurücknehmen" },
  day: { de: "Tag" },
  start: { de: "Beginn (Uhrzeit)" },
  hours: { de: "Dauer in Stunden" },
  strength: { de: "Stärke von 0 bis 10" },
  whatLike: { de: "Wie war er?" },
  withIt: { de: "Dazu (optional)" },
  acute: { de: "Akutmittel" },
  none: { de: "keine" },
  another: { de: "ein anderes" },
  medsHint: {
    de: {
      du: "Deine Bedarfsmedikamente erscheinen hier, sobald sie in deinem Medikamentenplan stehen.",
      sie: "Ihre Bedarfsmedikamente erscheinen hier, sobald sie in Ihrem Medikamentenplan stehen.",
    },
  },
  medPlan: { de: "Medikationsplan" },
  howWorked: { de: "Wie hat es gewirkt?" },
  save: { de: "Speichern" },
  today: { de: "Heute" },
  remove: { de: "entfernen" },
  removeNamed: { de: "entfernen: {what}" },
  months: { de: "Monate" },
  month: { de: "Monat" },
  attacks: { de: "Attacken" },
  headacheDays: { de: "Tage mit Kopfschmerz" },
  acuteDays: { de: "Tage mit Akutmittel" },
  meanStrength: { de: "Mittlere Stärke" },
  doctorsAsk: {
    de: "Ärztinnen und Ärzte fragen oft nach den Tagen mit Akutmitteln pro Monat; hier stehen sie, schlicht gezählt.",
  },
  twoWeeks: { de: "Die letzten zwei Wochen" },
  around: { de: "Schlaf, Zyklus, Stress und Wetter rund um die Attacken" },
  pattern: {
    de: {
      du: "Ein Muster in deinen eigenen Daten, keine Ursache und keine Vorhersage. Sprich darüber mit deiner Ärztin.",
      sie: "Ein Muster in Ihren eigenen Daten, keine Ursache und keine Vorhersage. Sprechen Sie darüber mit Ihrer Ärztin.",
    },
  },
  onAnalyses: {
    de: {
      du: "Auf der Analyse-Seite zeigt {brand} Zusammenhänge zwischen deinen Attacken und deinem Schlaf, Zyklus, Stress und dem Wetter, wie für alle deine Werte.",
      sie: "Auf der Analyse-Seite zeigt {brand} Zusammenhänge zwischen Ihren Attacken und Ihrem Schlaf, Zyklus, Stress und dem Wetter, wie für alle Ihre Werte.",
    },
  },
  toAnalyses: { de: "Zu den Analysen" },
  scrollable: { de: "Verschiebbare Tabelle" },
});
