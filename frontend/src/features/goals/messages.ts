// The texts of goals and self-experiments. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  goals: { de: "Ziele" },
  goalsLead: {
    de: {
      du: "Ein Ziel für einen Wert, und wie schnell du dorthin kommst. {brand} schaut auf den Trend der letzten acht Wochen, nicht auf einzelne Tage.",
      sie: "Ein Ziel für einen Wert, und wie schnell Sie dorthin kommen. {brand} schaut auf den Trend der letzten acht Wochen, nicht auf einzelne Tage.",
    },
  },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  seeCourse: { de: "Verlauf ansehen" },
  removeGoal: { de: "Ziel entfernen" },
  trial: { de: "Selbstversuch" },
  watching: { de: "Beobachtet:" },
  resultsSoFar: { de: "Ergebnis bisher" },
  finished: { de: "Abgeschlossene Selbstversuche" },
  newGoal: { de: "Neues Ziel" },
  value: { de: "Wert" },
  target: { de: "Ziel" },
  by: { de: "Bis (optional)" },
  setGoal: { de: "Ziel setzen" },
  wantToTry: {
    de: {
      du: "Willst du eine Veränderung ausprobieren und sehen, was sie bewirkt?",
      sie: "Wollen Sie eine Veränderung ausprobieren und sehen, was sie bewirkt?",
    },
  },
  startTrial: { de: "Selbstversuch starten" },
  trials: { de: "Selbstversuche" },
  trialsLead: {
    de: {
      du: "Probiere eine Veränderung eine Zeit lang aus, z. B. kein Kaffee nach 14 Uhr, und sieh, ob sich deine Werte von den Tagen davor unterscheiden. Ändere immer nur eine Sache.",
      sie: "Probieren Sie eine Veränderung eine Zeit lang aus, z. B. kein Kaffee nach 14 Uhr, und sehen Sie, ob sich Ihre Werte von den Tagen davor unterscheiden. Ändern Sie immer nur eine Sache.",
    },
  },
  before: { de: "vorher" },
  during: { de: "während" },
  result: { de: "Ergebnis" },
  method: {
    de: "Vergleich der Tageswerte (verlässlichste Datenquelle) der Tage davor mit den Tagen der Veränderung: Unterschied der Mittelwerte, seine Größe in Standardabweichungen (Hedges’ g) und Welch-Test mit der effektiven Zahl der Tage (benachbarte Tage ähneln sich). Er kann Erwartung, andere gleichzeitige Veränderungen oder Zufall nicht ausschließen.",
  },
  delete: { de: "Löschen" },
  newTrial: { de: "Neuer Selbstversuch" },
  readyMade: {
    de: { du: "Vorlagen, nach dem, was du willst:", sie: "Vorlagen, nach dem, was Sie wollen:" },
  },
  whatTry: {
    de: { du: "Was probierst du aus?", sie: "Was probieren Sie aus?" },
  },
  whatTryExample: { de: "z. B. kein Kaffee nach 14 Uhr" },
  howExactly: { de: "Wie genau (optional)" },
  whichValues: { de: "Woran soll es sich zeigen? Bis zu vier Werte." },
  anotherValue: { de: "Weiterer Wert" },
  none: { de: "– keiner –" },
  noValues: {
    de: {
      du: "Noch keine Werte aus den letzten Monaten: verbinde zuerst eine Datenquelle oder trage Werte ein.",
      sie: "Noch keine Werte aus den letzten Monaten: Verbinden Sie zuerst eine Datenquelle oder tragen Sie Werte ein.",
    },
  },
  start: { de: "Beginn" },
  days: { de: "Tage (verglichen mit ebenso vielen Tagen davor)" },
});
