// The texts of the address book. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Adressbuch" },
  lead: {
    de: {
      du: "Die Menschen, die dich begleiten: Therapie, Ärztinnen und Ärzte, ein Krisendienst, Menschen, denen du vertraust. Du kannst sie in deinem Krisenplan zeigen und Daten mit ihnen teilen. Fachleute mit {brand}-Konto halten ihre Angaben selbst aktuell.",
      sie: "Die Menschen, die Sie begleiten: Therapie, Ärztinnen und Ärzte, ein Krisendienst, Menschen, denen Sie vertrauen. Sie können sie in Ihrem Krisenplan zeigen und Daten mit ihnen teilen. Fachleute mit {brand}-Konto halten ihre Angaben selbst aktuell.",
    },
  },
  loading: { de: "Das Adressbuch wird geladen …" },
  failed: { de: "Das Adressbuch konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  changed: { de: "{name} hat die Kontaktdaten geändert." },
  phone: { de: "Telefon" },
  email: { de: "E-Mail" },
  address: { de: "Adresse" },
  organisation: { de: "Praxis" },
  name: { de: "Name" },
  gotIt: { de: "Verstanden" },
  addContact: { de: "Kontakt hinzufügen" },
  namePlaceholder: { de: "z. B. Dr. Anna Weber oder Praxis am Markt" },
  searchHint: {
    de: {
      du: "Während du tippst, sucht {brand} nach Fachleuten mit {brand}-Konto. Wähle eine aus, um sie zu verknüpfen; sonst bleibt der Kontakt nur deiner.",
      sie: "Während Sie tippen, sucht {brand} nach Fachleuten mit {brand}-Konto. Wählen Sie eine aus, um sie zu verknüpfen; sonst bleibt der Kontakt nur Ihrer.",
    },
  },
  noneFound: { de: "Keine Fachleute gefunden." },
  manyFound: { de: "{n} Fachleute gefunden, mit Tab erreichbar." },
  oneFound: { de: "Eine Fachperson gefunden, mit Tab erreichbar." },
  limited: {
    de: {
      du: "Du hast sehr oft gesucht. Bitte warte kurz oder trage den Kontakt von Hand ein.",
      sie: "Sie haben sehr oft gesucht. Bitte warten Sie kurz oder tragen Sie den Kontakt von Hand ein.",
    },
  },
  undo: { de: "Verknüpfung nicht übernehmen" },
  practice: { de: "Praxis oder Einrichtung" },
  role: { de: "Rolle" },
  note: {
    de: { du: "Notiz (nur für dich)", sie: "Notiz (nur für Sie)" },
  },
  add: { de: "Hinzufügen" },
  professionals: { de: "Fachleute und Dienste" },
  trusted: {
    de: { du: "Menschen, denen du vertraust", sie: "Menschen, denen Sie vertrauen" },
  },
  keepsCurrent: { de: "Hält die eigenen Angaben selbst aktuell" },
  account: { de: "{brand}-Konto" },
  gone: { de: "Konto nicht mehr verfügbar" },
  inCrisisPlan: { de: "in meinem Krisenplan" },
  change: { de: "Ändern" },
  showInCrisisPlan: { de: "In meinem Krisenplan zeigen" },
  save: { de: "Speichern" },
  unlink: { de: "Verknüpfung lösen" },
  delete: { de: "Löschen" },
  share: { de: "Daten mit diesem Kontakt teilen" },
  none: { de: "Noch keine Kontakte." },
});
