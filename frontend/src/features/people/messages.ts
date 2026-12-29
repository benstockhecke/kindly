// The texts of the page "People". Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Personen" },
  lead: {
    de: {
      du: "Wer dich begleitet und was du mit ihnen teilst.",
      sie: "Wer Sie begleitet und was Sie mit ihnen teilen.",
    },
  },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  whoLooked: { de: "Wer zuletzt hineingesehen hat" },
  nobodyLooked: {
    de: {
      du: "Noch niemand hat deine geteilten Daten angesehen.",
      sie: "Noch niemand hat Ihre geteilten Daten angesehen.",
    },
  },
  myShares: { de: "Meine Freigaben" },
  until: { de: "bis {day}" },
  noShares: {
    de: { du: "Du teilst gerade nichts.", sie: "Sie teilen gerade nichts." },
  },
  oneMore: { de: "{n} weiterer" },
  more: { de: "{n} weitere" },
  manageShares: { de: "Freigaben verwalten" },
  addressBook: { de: "Adressbuch" },
  inCrisisPlan: { de: "im Krisenplan" },
  noContacts: {
    de: {
      du: "Noch keine Kontakte: Ärztinnen und Ärzte, Therapie, Menschen deines Vertrauens.",
      sie: "Noch keine Kontakte: Ärztinnen und Ärzte, Therapie, Menschen Ihres Vertrauens.",
    },
  },
  allContactsOne: { de: "Alle {n} Kontakt" },
  allContacts: { de: "Alle {n} Kontakte" },
  addContact: { de: "Kontakt hinzufügen" },
  sharedWithMe: { de: "Mit mir geteilt" },
  sharesOne: {
    de: { du: "{n} Person teilt mit dir.", sie: "{n} Person teilt mit Ihnen." },
  },
  sharesMany: {
    de: { du: "{n} Personen teilen mit dir.", sie: "{n} Personen teilen mit Ihnen." },
  },
  mayAct: {
    de: { du: "Du darfst für jemanden handeln.", sie: "Sie dürfen für jemanden handeln." },
  },
  open: { de: "Öffnen" },
  nextSession: { de: "Für die nächste Stunde" },
  notesLead: {
    de: {
      du: "Worüber du sprechen möchtest, was passiert ist, eine Frage. Die gewählte Person sieht es bei deinen geteilten Daten. Es ist kein Chat: Niemand muss antworten.",
      sie: "Worüber Sie sprechen möchten, was passiert ist, eine Frage. Die gewählte Person sieht es bei Ihren geteilten Daten. Es ist kein Chat: Niemand muss antworten.",
    },
  },
  noteFor: { de: "Für" },
  note: { de: "Notiz" },
  leaveNote: { de: "Notiz hinterlassen" },
  deleteNote: { de: "Löschen" },
  noteFailed: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
});
