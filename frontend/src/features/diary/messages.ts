// The texts of the diary. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Tagebuch" },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  howNow: {
    de: { du: "Wie geht es dir gerade?", sie: "Wie geht es Ihnen gerade?" },
  },
  feelings: { de: "Gefühle" },
  goingOn: { de: "Was war los" },
  note: { de: "Notiz" },
  noteLabel: {
    de: { du: "Notiz (optional, nur für dich)", sie: "Notiz (optional, nur für Sie)" },
  },
  anotherTime: { de: "Anderer Zeitpunkt" },
  time: { de: "Zeitpunkt" },
  save: { de: "Speichern" },
  todaySoFar: { de: "Heute bisher" },
  allDays: { de: "Alle Tage im Kalender" },
  lookingBack: { de: "Rückblick auf den Tag" },
  doneToday: { de: "für heute erledigt; aufklappen zum Ändern" },
  aMinute: { de: "eine Minute für den Abend" },
  bestEvening: { de: "am besten abends" },
  day: { de: "Tag" },
  urges: { de: "Drang" },
  urgesHint: {
    de: {
      du: "Nur für dich, außer du gibst den Bereich „Drang und Selbstverletzung“ eigens frei. Jede Antwort ist freiwillig.",
      sie: "Nur für Sie, außer Sie geben den Bereich „Drang und Selbstverletzung“ eigens frei. Jede Antwort ist freiwillig.",
    },
  },
  no: { de: "nein" },
  yes: { de: "ja" },
  alreadyLooked: {
    de: {
      du: "Du hast heute schon zurückgeblickt; Speichern ersetzt den Eintrag.",
      sie: "Sie haben heute schon zurückgeblickt; Speichern ersetzt den Eintrag.",
    },
  },
  oneLookBack: {
    de: {
      du: "Ein Rückblick pro Tag; du kannst ihn später nachtragen oder ändern.",
      sie: "Ein Rückblick pro Tag; Sie können ihn später nachtragen oder ändern.",
    },
  },
  lookBack: { de: "Rückblick" },
  noUrges: { de: "kein Drang" },
  delete: { de: "Löschen" },
  deleteNamed: { de: "Löschen: {what}" },
  skillsUsed: { de: "Skills:" },
  unreadable: { de: "Diese Notiz lässt sich nicht lesen (Schlüssel fehlt)." },
  skills: { de: "Skills" },
  didHelp: { de: "Haben sie geholfen?" },
  somewhat: { de: "etwas" },
  clearly: { de: "deutlich" },
  months: { de: "Monate" },
  thisMonth: { de: "Dieser Monat" },
  today: { de: "heute" },
  mood: { de: "Stimmung" },
  energy: { de: "Energie" },
  tension: { de: "Anspannung" },
  monthLegend: {
    de: "Stimmung und Energie: Mittel des Tages; Anspannung: der höchste Wert. ✎ zeigt eine Notiz. Leere Tage sind einfach leer.",
  },
  month: { de: "Monat" },
  noEntries: { de: "An diesem Tag gibt es keine Einträge." },
  addToday: { de: "Etwas für heute eintragen" },
  weekLead: {
    de: {
      du: "Deine Woche auf einen Blick, für dich oder zum Mitnehmen in die Therapie. Leere Felder sind Tage ohne Eintrag, nicht null.",
      sie: "Ihre Woche auf einen Blick, für Sie oder zum Mitnehmen in die Therapie. Leere Felder sind Tage ohne Eintrag, nicht null.",
    },
  },
  previousWeek: { de: "Woche davor" },
  nextWeek: { de: "Woche danach" },
  weekShared: {
    de: {
      du: "Wem du den Bereich „Befinden“ freigibst, sieht diese Karte auch; die Zeilen zu Drang und Selbstverletzung nur, wenn du diesen Bereich eigens freigibst. Notizen werden nie geteilt.",
      sie: "Wem Sie den Bereich „Befinden“ freigeben, sieht diese Karte auch; die Zeilen zu Drang und Selbstverletzung nur, wenn Sie diesen Bereich eigens freigeben. Notizen werden nie geteilt.",
    },
  },
  swingsHint: { de: "Mittlere Veränderung von einem Eintrag zum nächsten, in Punkten von 0–100" },
  swings: { de: "Schwankung zwischen Einträgen" },
  moments: { de: "Momentaufnahmen" },
  noEntriesWeek: { de: "Keine Einträge in dieser Woche." },
  scrollable: { de: "Verschiebbare Tabelle" },
});
