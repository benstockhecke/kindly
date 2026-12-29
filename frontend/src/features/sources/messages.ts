// The texts of the data sources. What kindly says about a source (status, problems, what was fetched) and the
// explanations before connecting or deleting come in the server's words.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  sources: { de: "Datenquellen" },
  back: { de: "← Datenquellen" },
  lead: {
    de: {
      du: "{brand} holt deine Daten in regelmäßigen Abständen aus den verbundenen Datenquellen und speichert sie unverändert. Ein Klick auf eine Datenquelle zeigt Einzelheiten und Einstellungen.",
      sie: "{brand} holt Ihre Daten in regelmäßigen Abständen aus den verbundenen Datenquellen und speichert sie unverändert. Ein Klick auf eine Datenquelle zeigt Einzelheiten und Einstellungen.",
    },
  },
  whichCounts: { de: "Welche Datenquelle zählt, wenn mehrere dasselbe messen?" },
  yours: {
    de: { du: "Deine Datenquellen", sie: "Ihre Datenquellen" },
  },
  noneYet: {
    de: {
      du: "Noch keine Datenquelle verbunden. Wähle unten eine aus.",
      sie: "Noch keine Datenquelle verbunden. Wählen Sie unten eine aus.",
    },
  },
  more: { de: "Weitere Datenquellen" },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notDone: { de: "Das hat nicht geklappt. Bitte noch einmal versuchen." },
  keptData: { de: "Daten aus einer früheren Verbindung sind noch gespeichert." },
  deleteKept: { de: "Gespeicherte Daten löschen" },
  connection: { de: "Verbindung" },
  tasksFrom: { de: "Aufgaben aus {brand}" },
  writeSettings: { de: "So legt {brand} Einträge dort an" },
  save: { de: "Speichern" },
  createdBy: { de: "Von {brand} angelegt" },
  latest: { de: "Neueste Werte aus dieser Datenquelle" },
  devices: { de: "Geräte" },
  addDevice: { de: "Gerät hinzufügen" },
  perType: { de: "Abruf je Datenart" },
  dataTypes: { de: "Datenarten" },
  dataTypesNote: {
    de: {
      du: "{brand} holt nur, was du ankreuzt. Abschalten beendet den Abruf; Gespeichertes bleibt und zählt weiter in deinen Auswertungen, bis du es löschst.",
      sie: "{brand} holt nur, was Sie ankreuzen. Abschalten beendet den Abruf; Gespeichertes bleibt und zählt weiter in Ihren Auswertungen, bis Sie es löschen.",
    },
  },
  notMapped: { de: "Wird gespeichert, aber noch nicht ausgewertet." },
  deleteStored: { de: "Löschen" },
  runs: { de: "Letzte Läufe" },
  cancel: { de: "Abbrechen" },
  nothingListedYet: { de: "Die Liste kommt mit dem nächsten Abgleich, meist innerhalb einer Minute." },
  switchOn: { de: "Aktivieren" },
  switchOff: { de: "Deaktivieren" },
  switchOnNamed: { de: "{name} aktivieren: unter „Eintragen“ zeigen" },
  switchOffNamed: { de: "{name} deaktivieren: nicht mehr unter „Eintragen“, Daten bleiben" },
});
