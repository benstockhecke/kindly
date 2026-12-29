// The texts of "My stress" and the short exercises. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  myStress: { de: "Mein Stress" },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  whereFrom: { de: "Woher kommt er? (optional)" },
  save: { de: "Speichern" },
  calmDown: { de: "Zur Ruhe kommen" },
  minutesShort: { de: "{n} min" },
  allExercises: { de: "Alle Übungen" },
  fourWeeks: { de: "Die letzten vier Wochen" },
  nothingYet: {
    de: {
      du: "Notiere ab und zu deinen Stress und probier eine Übung aus: Nach ein paar Tagen siehst du hier, wie gestresst du warst, woher es kam und was dir hilft.",
      sie: "Notieren Sie ab und zu Ihren Stress und probieren Sie eine Übung aus: Nach ein paar Tagen sehen Sie hier, wie gestresst Sie waren, woher es kam und was Ihnen hilft.",
    },
  },
  whyDiffer: { de: "Warum unterschiedlich?" },
  differ: {
    de: {
      du: "Die Uhr misst, wie aktiviert dein Körper ist (aus der Herzfrequenzvariabilität); das steigt auch bei Sport, Kaffee, Alkohol oder einem Infekt. Erlebter und gemessener Stress hängen zusammen, sind aber nicht dasselbe.",
      sie: "Die Uhr misst, wie aktiviert Ihr Körper ist (aus der Herzfrequenzvariabilität); das steigt auch bei Sport, Kaffee, Alkohol oder einem Infekt. Erlebter und gemessener Stress hängen zusammen, sind aber nicht dasselbe.",
    },
  },
  whenHigh: {
    de: { du: "Was los war, wenn du sehr gestresst warst", sie: "Was los war, wenn Sie sehr gestresst waren" },
  },
  whatHelps: {
    de: { du: "Was dir hilft", sie: "Was Ihnen hilft" },
  },
  ownRatings: {
    de: {
      du: "Aus deinen eigenen Bewertungen vorher und nachher, über die letzten zwölf Monate. Das zeigt, was dir guttut, nicht, was allgemein wirkt.",
      sie: "Aus Ihren eigenen Bewertungen vorher und nachher, über die letzten zwölf Monate. Das zeigt, was Ihnen guttut, nicht, was allgemein wirkt.",
    },
  },
  findOut: {
    de: { du: "Herausfinden, was dir hilft", sie: "Herausfinden, was Ihnen hilft" },
  },
  tryChange: {
    de: {
      du: "Probiere eine Änderung ein paar Wochen lang aus; {brand} vergleicht die Tage mit den Wochen davor.",
      sie: "Probieren Sie eine Änderung ein paar Wochen lang aus; {brand} vergleicht die Tage mit den Wochen davor.",
    },
  },
  exercises: { de: "Übungen" },
  shortExercises: { de: "Kurze Übungen" },
  exercisesLead: {
    de: {
      du: "Zwei bis zehn Minuten, aus Achtsamkeit und Atmung. Probier mehrere aus; nach einer Weile zeigt {brand}, welche dich am meisten beruhigen.",
      sie: "Zwei bis zehn Minuten, aus Achtsamkeit und Atmung. Probieren Sie mehrere aus; nach einer Weile zeigt {brand}, welche Sie am meisten beruhigen.",
    },
  },
  ifRestless: {
    de: {
      du: "Wenn eine Übung dich unruhiger oder ängstlicher macht, hör auf, öffne die Augen und atme normal. Bei Traumafolgen oder starker Angst übst du am besten gemeinsam mit deiner Therapeutin oder deinem Therapeuten.",
      sie: "Wenn eine Übung Sie unruhiger oder ängstlicher macht, hören Sie auf, öffnen Sie die Augen und atmen Sie normal. Bei Traumafolgen oder starker Angst üben Sie am besten gemeinsam mit Ihrer Therapeutin oder Ihrem Therapeuten.",
    },
  },
  howTense: {
    de: { du: "Wie angespannt bist du gerade? (optional)", sie: "Wie angespannt sind Sie gerade? (optional)" },
  },
  calm: { de: "0 ruhig" },
  veryTense: { de: "10 sehr angespannt" },
  minutes: { de: "Minuten" },
  start: { de: "Starten" },
  stopTimer: { de: "Zeit anhalten" },
  timeUp: {
    de: {
      du: "Die Zeit ist um. Nimm dir einen Moment, bevor du weitermachst.",
      sie: "Die Zeit ist um. Nehmen Sie sich einen Moment, bevor Sie weitermachen.",
    },
  },
  andNow: { de: "Und jetzt? (optional)" },
  done: { de: "Fertig" },
  stopWithout: { de: "Ohne Speichern beenden" },
  stoppingFine: {
    de: {
      du: "Aufhören ist immer in Ordnung. Wenn eine Übung dich unruhiger oder ängstlicher macht, öffne die Augen und atme normal.",
      sie: "Aufhören ist immer in Ordnung. Wenn eine Übung Sie unruhiger oder ängstlicher macht, öffnen Sie die Augen und atmen Sie normal.",
    },
  },
});
