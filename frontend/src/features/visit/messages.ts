// The texts of the report for an appointment and the emergency card. Entries that address the person carry
// both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  report: { de: "Mitbringbogen" },
  reportLead: {
    de: {
      du: "Eine Seite mit dem, wonach deine Ärztin oder dein Therapeut meist fragt. Drucke sie aus oder zeige sie auf dem Handy.",
      sie: "Eine Seite mit dem, wonach Ihre Ärztin oder Ihr Therapeut meist fragt. Drucken Sie sie aus oder zeigen Sie sie auf dem Handy.",
    },
  },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  reportFor: { de: "Bogen für" },
  period: { de: "Zeitraum" },
  days: { de: "{p} Tage" },
  print: { de: "Drucken" },
  writeQuestions: { de: "Fragen notieren" },
  yourQuestions: {
    de: { du: "Deine Fragen für den Termin", sie: "Ihre Fragen für den Termin" },
  },
  save: { de: "Speichern" },
  menopauseQuestions: { de: "Fragen zu den Wechseljahren, die viele Frauen stellen" },
  takeOver: { de: "übernehmen" },
  card: { de: "Notfallpass" },
  cardLead: {
    de: {
      du: "Was Helfende wissen müssen, wenn du nicht für dich sprechen kannst. Drucke die Karte fürs Portemonnaie oder halte diese Seite bereit. Sie ersetzt nicht den Notfalldatensatz auf der Gesundheitskarte und keine Patientenverfügung.",
      sie: "Was Helfende wissen müssen, wenn Sie nicht für sich sprechen können. Drucken Sie die Karte fürs Portemonnaie oder halten Sie diese Seite bereit. Sie ersetzt nicht den Notfalldatensatz auf der Gesundheitskarte und keine Patientenverfügung.",
    },
  },
  emergencyInfo: { de: "Notfallinformationen" },
  bloodGroup: { de: "Blutgruppe" },
  allergies: { de: "Allergien und Unverträglichkeiten" },
  conditions: { de: "Erkrankungen" },
  implants: { de: "Implantate, Geräte" },
  medsAndSupplements: { de: "Medikamente und Nahrungsergänzung" },
  supplements: { de: "Nahrungsergänzung" },
  donor: { de: "Organspende" },
  other: { de: "Weiteres" },
  pleaseCall: { de: "Bitte anrufen" },
  cut: { de: "An der gestrichelten Linie ausschneiden und einmal in der Mitte falten." },
  change: { de: "Ändern" },
  unknown: { de: "unbekannt" },
  allergiesHint: { de: "z. B. Penicillin, Latex" },
  conditionsHint: { de: "z. B. Diabetes, Epilepsie, Schlafapnoe (CPAP)" },
  implantsHint: { de: "z. B. Herzschrittmacher, Insulinpumpe" },
  donorHint: { de: "z. B. ja, Ausweis im Portemonnaie" },
  otherHint: { de: "z. B. Patientenverfügung bei meinem Partner" },
  whomToCall: {
    de: {
      du: "Wen anrufen (aus deinem Adressbuch, bis zu fünf)",
      sie: "Wen anrufen (aus Ihrem Adressbuch, bis zu fünf)",
    },
  },
  bookEmpty: {
    de: { du: "Dein Adressbuch ist leer.", sie: "Ihr Adressbuch ist leer." },
  },
  addressBook: { de: "Adressbuch" },
  medsFromPlan: {
    de: {
      du: "Die Medikamente kommen aus deinem Medikationsplan.",
      sie: "Die Medikamente kommen aus Ihrem Medikationsplan.",
    },
  },
});
