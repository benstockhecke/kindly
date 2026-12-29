// The texts of "Modules and packages". Names and descriptions of packages and modules come from the server.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Themen und Funktionen" },
  lead: {
    de: {
      du: "{brand} zeigt nur, was du nutzt. Wähle ein Thema als Start und schalte einzelne Funktionen ein oder aus. Ausschalten blendet eine Funktion aus; deine Daten bleiben. Geteilte Bereiche ruhen, solange ihre Funktionen aus sind.",
      sie: "{brand} zeigt nur, was Sie nutzen. Wählen Sie ein Thema als Start und schalten Sie einzelne Funktionen ein oder aus. Ausschalten blendet eine Funktion aus; Ihre Daten bleiben. Geteilte Bereiche ruhen, solange ihre Funktionen aus sind.",
    },
  },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notDone: { de: "Das hat nicht geklappt. Bitte noch einmal versuchen." },
  isOff: { de: "„{name}“ ist ausgeschaltet." },
  onNow: { de: "Jetzt einschalten" },
  recommends: { de: "{who} empfiehlt das Thema „{name}“." },
  readNote: { de: "Ich habe den Hinweis zum Drang gelesen." },
  addPackage: { de: "Thema hinzufügen" },
  notNow: { de: "Jetzt nicht" },
  withSources: {
    de: { du: "Mit deinen Datenquellen ({names})", sie: "Mit Ihren Datenquellen ({names})" },
  },
  theseShow: {
    de: {
      du: "Diese Funktionen zeigen, was deine Datenquellen liefern:",
      sie: "Diese Funktionen zeigen, was Ihre Datenquellen liefern:",
    },
  },
  tapOn: { de: "Tippen zum Einschalten" },
  tapOff: { de: "Tippen zum Ausschalten" },
  marks: {
    de: {
      du: "markiert Funktionen, die deine Datenquellen füllen, bei den Themen und den einzelnen Funktionen. Ziele und Auswertungen arbeiten mit all deinen Daten.",
      sie: "markiert Funktionen, die Ihre Datenquellen füllen, bei den Themen und den einzelnen Funktionen. Ziele und Auswertungen arbeiten mit all Ihren Daten.",
    },
  },
  nothingShown: {
    de: {
      du: "Deine Datenquellen liefern noch nichts, was eine Funktion eigens zeigt; Ziele und Auswertungen arbeiten mit allem.",
      sie: "Ihre Datenquellen liefern noch nichts, was eine Funktion eigens zeigt; Ziele und Auswertungen arbeiten mit allem.",
    },
  },
  noSource: {
    de: "Noch keine Datenquelle verbunden. Schlaf, Training, Stress und Ernährung füllen sich von selbst aus einer Uhr, einer Trainings-App oder einem Ernährungstagebuch.",
  },
  connect: { de: "Datenquellen verbinden" },
  sections: { de: "Abschnitte" },
  packages: { de: "Themen" },
  single: { de: "Einzelne Funktionen" },
  whatOccupies: {
    de: { du: "Was beschäftigt dich gerade?", sie: "Was beschäftigt Sie gerade?" },
  },
  suggests: {
    de: { du: "{brand} schlägt dir Themen vor", sie: "{brand} schlägt Ihnen Themen vor" },
  },
  chooseAll: {
    de: { du: "Wähle alles, was passt", sie: "Wählen Sie alles, was passt" },
  },
  yourAge: {
    de: { du: "Dein Alter", sie: "Ihr Alter" },
  },
  suggest: { de: "Themen vorschlagen" },
  ourSuggestion: { de: "Unser Vorschlag:" },
  chooseOne: {
    de: { du: "Wähle oben mindestens eine Sache.", sie: "Wählen Sie oben mindestens eine Sache." },
  },
  nOn: { de: "{n} an" },
  switchSingle: { de: "Einzelne Funktionen an- oder ausschalten" },
  advanced: { de: "für die ausführliche Ansicht" },
  inPackages: { de: "In" },
  skills: { de: "Skills (DBT):" },
  always: {
    de: {
      du: "Immer da: Heute, deine Werte, Kalender und Erinnerungen, Dokumente, Adressbuch, Teilen.",
      sie: "Immer da: Heute, Ihre Werte, Kalender und Erinnerungen, Dokumente, Adressbuch, Teilen.",
    },
  },
  save: { de: "Speichern" },
  switchedOn: { de: "eingeschaltet" },
  blocksOn: { de: "{n} von {m} Funktionen an" },
  switchOn: { de: "Einschalten" },
  switchOff: { de: "Ausschalten" },
  yesOff: { de: "Ja, ausschalten" },
  cancel: { de: "Abbrechen" },
  fromSources: {
    de: { du: "Daten aus deinen Datenquellen: {names}", sie: "Daten aus Ihren Datenquellen: {names}" },
  },
});
