// The texts of the manual entries. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Eigene Einträge" },
  lead: {
    de: {
      du: "Bereich aufklappen, eintragen, was du gemessen hast, speichern. An ihrem Tag zählen deine Eingaben zuerst.",
      sie: "Bereich aufklappen, eintragen, was Sie gemessen haben, speichern. An ihrem Tag zählen Ihre Eingaben zuerst.",
    },
  },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  caliper: { de: "Körperfett aus Hautfalten, mit einer Messzange (optional)" },
  caliperMissing: {
    de: {
      du: "Damit {brand} das Körperfett berechnen kann, fehlt in deinem Profil: {what}.",
      sie: "Damit {brand} das Körperfett berechnen kann, fehlt in Ihrem Profil: {what}.",
    },
  },
  caliperHint: {
    de: "Aus den drei Hautfalten berechnet {brand} das Körperfett (Jackson-Pollock). Hautfalten schwanken stark, wenn die Stelle nicht jedes Mal genau dieselbe ist.",
  },
  tapeMissing: {
    de: {
      du: "Damit {brand} Taille-zu-Größe und Körperfett berechnen kann, fehlt in deinem Profil: {what}.",
      sie: "Damit {brand} Taille-zu-Größe und Körperfett berechnen kann, fehlt in Ihrem Profil: {what}.",
    },
  },
  tapeHint: {
    de: {
      du: "Aus Taille, Hals (bei Frauen auch Hüfte) und deiner Größe berechnet {brand} das Verhältnis von Taille zu Größe und das Körperfett.",
      sie: "Aus Taille, Hals (bei Frauen auch Hüfte) und Ihrer Größe berechnet {brand} das Verhältnis von Taille zu Größe und das Körperfett.",
    },
  },
  profile: { de: "Profil" },
  date: { de: "Datum" },
  time: { de: "Uhrzeit (optional)" },
  save: { de: "Speichern" },
  lab: { de: "Laborwerte" },
  labWith: { de: "mit Referenzbereich und Labor" },
  toLab: { de: "Zu den Laborwerten" },
  lastEntries: {
    de: { du: "Deine letzten Eingaben", sie: "Ihre letzten Eingaben" },
  },
  values: { de: "Werte" },
  actions: { de: "Löschen" },
  delete: { de: "Löschen" },
  deleteOf: { de: "Eintrag vom {at} löschen" },
  none: { de: "Noch keine eigenen Eingaben." },
});
