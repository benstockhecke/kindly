// The texts of the pages about how kindly reads the data. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  myValues: { de: "Meine Werte" },
  save: { de: "Speichern" },
  // laboratory values
  lab: { de: "Laborwerte" },
  labLead: {
    de: {
      du: "Trage Werte aus deinen Laborbefunden ein. {brand} speichert sie wie importierte Daten und rechnet sie je Messgröße in eine Einheit um, damit Werte verschiedener Labore vergleichbar sind.",
      sie: "Tragen Sie Werte aus Ihren Laborbefunden ein. {brand} speichert sie wie importierte Daten und rechnet sie je Messgröße in eine Einheit um, damit Werte verschiedener Labore vergleichbar sind.",
    },
  },
  enterValue: { de: "Wert eintragen" },
  date: { de: "Datum" },
  quantity: { de: "Messgröße" },
  entered: { de: "Eingegeben" },
  reference: { de: "Referenzbereich" },
  actions: { de: "Ändern oder löschen" },
  low: { de: "unter dem Bereich" },
  high: { de: "über dem Bereich" },
  change: { de: "Ändern" },
  delete: { de: "Löschen" },
  deleteNamed: { de: "{name} vom {day} löschen" },
  noLab: { de: "Noch keine Laborwerte." },
  whichValue: { de: "Welcher Wert?" },
  findValue: { de: "Wert suchen" },
  noMatch: { de: "Kein Wert passt." },
  valueMissing: {
    de: "Der Wert steht nicht in der Liste? Trag ihn einmalig mit eigenem Namen ein; dauerhaft kann ihn die Verwaltung in den Katalog aufnehmen.",
  },
  ownValue: { de: "Anderen Wert eintragen" },
  fName: { de: "Name des Werts" },
  fNote: { de: "Kommentar (optional)" },
  fValue: { de: "Wert" },
  fUnit: { de: "Einheit" },
  fSampledOn: { de: "Datum der Blutabnahme" },
  fSampledTime: { de: "Uhrzeit (falls bekannt)" },
  fReferenceLow: { de: "Referenzbereich von" },
  fReferenceHigh: { de: "Referenzbereich bis" },
  fLab: { de: "Labor oder Praxis (optional)" },
  storedAs: {
    de: {
      du: "{brand} speichert den Wert umgerechnet in {unit}; deine Eingabe bleibt zusätzlich erhalten.",
      sie: "{brand} speichert den Wert umgerechnet in {unit}; Ihre Eingabe bleibt zusätzlich erhalten.",
    },
  },
  cancel: { de: "Abbrechen" },
  // order of the sources
  order: { de: "Reihenfolge der Datenquellen" },
  orderLead: {
    de: {
      du: "Messen mehrere Datenquellen an einem Tag denselben Wert, verwendet {brand} einen davon. Ohne deine Wahl zählt die verlässlichere Art von Datenquelle: Labor vor Medizingerät vor Uhr oder Armband vor App. Hier kannst du je Bereich eine eigene Reihenfolge festlegen.",
      sie: "Messen mehrere Datenquellen an einem Tag denselben Wert, verwendet {brand} einen davon. Ohne Ihre Wahl zählt die verlässlichere Art von Datenquelle: Labor vor Medizingerät vor Uhr oder Armband vor App. Hier können Sie je Bereich eine eigene Reihenfolge festlegen.",
    },
  },
  orderBackwards: {
    de: {
      du: "Eine Änderung gilt rückwirkend: Alle deine Tageswerte, Trends und Auswertungen werden neu berechnet.",
      sie: "Eine Änderung gilt rückwirkend: Alle Ihre Tageswerte, Trends und Auswertungen werden neu berechnet.",
    },
  },
  ownOrder: {
    de: { du: "Deine Reihenfolge:", sie: "Ihre Reihenfolge:" },
  },
  basicRule: { de: "Grundregel:" },
  up: { de: "nach oben" },
  down: { de: "nach unten" },
  furtherUp: { de: "{name} weiter nach oben" },
  furtherDown: { de: "{name} weiter nach unten" },
  against: {
    de: {
      du: "{a} ({aKind}) steht vor {b} ({bKind}). Die zweite Art von Datenquelle misst in der Regel genauer. Behalte die Reihenfolge nur, wenn du einen Grund hast, etwa weil du das Gerät regelmäßiger trägst.",
      sie: "{a} ({aKind}) steht vor {b} ({bKind}). Die zweite Art von Datenquelle misst in der Regel genauer. Behalten Sie die Reihenfolge nur, wenn Sie einen Grund haben, etwa weil Sie das Gerät regelmäßiger tragen.",
    },
  },
  backToRule: { de: "Zurück zur Grundregel" },
  nothingToOrder: {
    de: {
      du: "Keine zwei deiner Datenquellen messen denselben Wert, es gibt also nichts zu entscheiden. Diese Seite füllt sich, sobald du eine zweite Datenquelle für dasselbe verbindest, zum Beispiel eine zweite Uhr.",
      sie: "Keine zwei Ihrer Datenquellen messen denselben Wert, es gibt also nichts zu entscheiden. Diese Seite füllt sich, sobald Sie eine zweite Datenquelle für dasselbe verbinden, zum Beispiel eine zweite Uhr.",
    },
  },
  // linking
  linking: { de: "Zusammengehörende Aufzeichnungen" },
  linkingLead: {
    de: {
      du: "Oft zeichnen mehrere Datenquellen dasselbe auf: die Uhr und das CPAP-Gerät dieselbe Nacht, Hevy und die Uhr dasselbe Training. Hier wählst du, wie {brand} entscheidet, was zusammengehört. Nichts wird verschmolzen oder geht verloren; eine Änderung wirkt sofort und lässt sich jederzeit zurücknehmen. Was du von Hand zusammengeführt oder herausgenommen hast, bleibt immer so.",
      sie: "Oft zeichnen mehrere Datenquellen dasselbe auf: die Uhr und das CPAP-Gerät dieselbe Nacht, Hevy und die Uhr dasselbe Training. Hier wählen Sie, wie {brand} entscheidet, was zusammengehört. Nichts wird verschmolzen oder geht verloren; eine Änderung wirkt sofort und lässt sich jederzeit zurücknehmen. Was Sie von Hand zusammengeführt oder herausgenommen haben, bleibt immer so.",
    },
  },
  method: { de: "Verfahren" },
  defaultMethod: { de: "Voreinstellung" },
  version: { de: "Version {version}." },
  whereFrom: { de: "Woher die Idee stammt" },
});
