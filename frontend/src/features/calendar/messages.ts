// The texts of the calendar. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Kalender" },
  lead: {
    de: {
      du: "Die Form deiner Woche: Termine, Routinen, Aktivitäten, Pausen. Nicht um jede Stunde zu füllen, sondern um den Tagen etwas Halt zu geben. Später kann deine Therapie Einträge vorschlagen; du entscheidest, was du übernimmst.",
      sie: "Die Form Ihrer Woche: Termine, Routinen, Aktivitäten, Pausen. Nicht um jede Stunde zu füllen, sondern um den Tagen etwas Halt zu geben. Später kann Ihre Therapie Einträge vorschlagen; Sie entscheiden, was Sie übernehmen.",
    },
  },
  loading: { de: "Der Kalender wird geladen …" },
  failed: { de: "Der Kalender konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  oneSuggestion: {
    de: { du: "1 Vorschlag wartet auf deine Antwort.", sie: "1 Vorschlag wartet auf Ihre Antwort." },
  },
  suggestions: {
    de: { du: "{n} Vorschläge warten auf deine Antwort.", sie: "{n} Vorschläge warten auf Ihre Antwort." },
  },
  view: { de: "Ansicht" },
  day: { de: "Tag" },
  week: { de: "Woche" },
  list: { de: "Liste" },
  weeks: { de: "Wochen" },
  previousDay: { de: "Vorheriger Tag" },
  nextDay: { de: "Nächster Tag" },
  today: { de: "Heute" },
  previousWeek: { de: "Woche davor" },
  nextWeek: { de: "Woche danach" },
  thisWeek: { de: "Diese Woche" },
  daysOfWeek: { de: "Tage der Woche" },
  changeEntry: { de: "Eintrag ändern" },
  addEntry: { de: "Etwas eintragen" },
  note: {
    de: { du: "Notiz (nur für dich)", sie: "Notiz (nur für Sie)" },
  },
  save: { de: "Speichern" },
  enter: { de: "Eintragen" },
  cancel: { de: "Abbrechen" },
  gridHint: {
    de: {
      du: "Klicke auf eine freie Zeit, um dort etwas einzutragen; klicke auf einen Eintrag, um ihn zu ändern. Mit der Maus kannst du einen Eintrag auf eine andere Zeit oder einen anderen Tag ziehen.",
      sie: "Klicken Sie auf eine freie Zeit, um dort etwas einzutragen; klicken Sie auf einen Eintrag, um ihn zu ändern. Mit der Maus können Sie einen Eintrag auf eine andere Zeit oder einen anderen Tag ziehen.",
    },
  },
  entriesOfDay: { de: "Einträge des Tages" },
  otherCalendar: {
    de: { du: "In deinem anderen Kalender", sie: "In Ihrem anderen Kalender" },
  },
  appearsIn: {
    de: {
      du: "Deine Einträge erscheinen auch bei {name}, im Kalender „{brand}“.",
      sie: "Ihre Einträge erscheinen auch bei {name}, im Kalender „{brand}“.",
    },
  },
  settings: { de: "Einstellungen" },
  showIn: {
    de: { du: "Deine Einträge auch bei {name} zeigen", sie: "Ihre Einträge auch bei {name} zeigen" },
  },
  oneAtATime: { de: "Oder einzeln: ⤓ neben einem Eintrag lädt eine Datei, die jede Kalender-App öffnet." },
  what: { de: "Was" },
  whatExample: { de: "z. B. Therapie, Spaziergang, Freundin anrufen" },
  kind: { de: "Art" },
  time: { de: "Uhrzeit (optional)" },
  from: { de: "von" },
  to: { de: "bis" },
  weekly: { de: "Jede Woche an diesem Wochentag (Routine)" },
  allDay: { de: "Ganztägig" },
  scrollable: { de: "Verschiebbarer Kalender" },
  suggested: { de: "vorgeschlagen" },
  accept: { de: "Annehmen" },
  decline: { de: "Ablehnen" },
  change: { de: "Ändern" },
  changeNamed: { de: "Ändern: {title}" },
  done: { de: "Erledigt" },
  toOtherApp: { de: "In eine andere Kalender-App übernehmen (Datei)" },
  delete: { de: "Löschen" },
  rate: { de: "bewerten" },
});
