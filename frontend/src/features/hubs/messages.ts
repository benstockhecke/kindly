// The texts of the hub pages. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  enter: { de: "Eintragen" },
  whatToNote: {
    de: { du: "Was möchtest du festhalten?", sie: "Was möchten Sie festhalten?" },
  },
  recent: { de: "Zuletzt" },
  uploadNote: {
    de: {
      du: "Exportiere die Datei in der App des Geräts und lade sie hier hoch.",
      sie: "Exportieren Sie die Datei in der App des Geräts und laden Sie sie hier hoch.",
    },
  },
  missing: { de: "Fehlt etwas?" },
  todayAt: { de: "heute ✓ {at}" },
  todayAtSaid: { de: "heute {at} eingetragen" },
  doneOf: { de: "{done} von {due}" },
  doneOfSaid: { de: "heute {done} von {due} abgehakt" },
  lastImport: { de: "zuletzt {day}" },
  lastImportSaid: { de: "zuletzt hochgeladen am {day}" },
  modules: { de: "Themen und Funktionen" },
  topics: { de: "Meine Themen" },
  noTopic: {
    de: {
      du: "Hier ist noch nichts. Wähle unter „Themen und Funktionen“ ein Thema für deine Lage, zum Beispiel „Wechseljahre“, „Stress und Balance“ oder „Schmerz“. Es erscheint dann hier mit einer eigenen Seite.",
      sie: "Hier ist noch nichts. Wählen Sie unter „Themen und Funktionen“ ein Thema für Ihre Lage, zum Beispiel „Wechseljahre“, „Stress und Balance“ oder „Schmerz“. Es erscheint dann hier mit einer eigenen Seite.",
    },
  },
  chooseTopics: { de: "Themen wählen" },
  changeTopics: { de: "Themen hinzufügen oder entfernen" },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  // the page of one topic
  howNow: {
    de: { du: "Wie geht es dir gerade?", sie: "Wie geht es Ihnen gerade?" },
  },
  moreInDiary: { de: "Mehr im Tagebuch" },
  save: { de: "Speichern" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  whereYouStand: {
    de: { du: "Wo du stehst", sie: "Wo Sie stehen" },
  },
  fourWeeks: { de: "Mittel der letzten vier Wochen; die kleine Linie: die letzten acht Wochen." },
  noValues: {
    de: {
      du: "Noch keine Werte aus den letzten vier Wochen. Sobald du etwas einträgst, steht es hier.",
      sie: "Noch keine Werte aus den letzten vier Wochen. Sobald Sie etwas eintragen, steht es hier.",
    },
  },
  whatDone: {
    de: { du: "Was du schon getan hast", sie: "Was Sie schon getan haben" },
  },
  nothingDone: { de: "In den letzten zwei Wochen noch nichts. Ein erster kleiner Eintrag reicht." },
  whatHelps: {
    de: { du: "Was dir jetzt helfen kann", sie: "Was Ihnen jetzt helfen kann" },
  },
  tryOut: { de: "Etwas ausprobieren" },
  goodToday: {
    de: { du: "Was dir heute guttun könnte", sie: "Was Ihnen heute guttun könnte" },
  },
  howFeel: {
    de: { du: "Wie fühlst du dich heute?", sie: "Wie fühlen Sie sich heute?" },
  },
  answerFirst: {
    de: {
      du: "Deine eigene Antwort kommt zuerst; dann ein paar Möglichkeiten für heute, erklärt aus deinen Daten.",
      sie: "Ihre eigene Antwort kommt zuerst; dann ein paar Möglichkeiten für heute, erklärt aus Ihren Daten.",
    },
  },
  fromData: {
    de: { du: "Aus deinen Daten:", sie: "Aus Ihren Daten:" },
  },
  differs: {
    de: {
      du: "Wie du dich fühlst und was die Messwerte sagen, weicht heute voneinander ab. Was du fühlst, zählt zuerst.",
      sie: "Wie Sie sich fühlen und was die Messwerte sagen, weicht heute voneinander ab. Was Sie fühlen, zählt zuerst.",
    },
  },
  optionsNot: {
    de: {
      du: "Möglichkeiten, keine Anweisungen. Du weißt am besten, was heute passt.",
      sie: "Möglichkeiten, keine Anweisungen. Sie wissen am besten, was heute passt.",
    },
  },
});
