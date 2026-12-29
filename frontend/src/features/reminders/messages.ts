// The texts of the reminders. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Erinnerungen" },
  lead: {
    de: {
      du: "{brand} erinnert dich auf der Startseite unter „Heute“ und, wenn du willst, per E-Mail. Die E-Mail sagt nie, worum es geht.",
      sie: "{brand} erinnert Sie auf der Startseite unter „Heute“ und, wenn Sie wollen, per E-Mail. Die E-Mail sagt nie, worum es geht.",
    },
  },
  loading: { de: "Die Erinnerungen werden geladen …" },
  failed: { de: "Die Erinnerungen konnten nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  today: { de: "Heute" },
  done: { de: "fertig" },
  putAside: { de: "zurückgestellt" },
  notToday: { de: "heute nicht" },
  doneNamed: { de: "{title} um {time}: fertig" },
  notTodayNamed: { de: "{title} um {time}: heute nicht" },
  yours: {
    de: { du: "Deine Erinnerungen", sie: "Ihre Erinnerungen" },
  },
  alsoEmail: { de: "auch per E-Mail" },
  paused: { de: "angehalten" },
  pause: { de: "pausieren" },
  resume: { de: "fortsetzen" },
  noEmail: { de: "keine E-Mail" },
  delete: { de: "Löschen" },
  changeThere: { de: "dort ändern" },
  of: { de: "{title}: {action}" },
  none: {
    de: {
      du: "Noch keine Erinnerungen. Medikamente, Aufgaben und Fragebögen bringen eigene mit; hier kannst du einen Check-in fürs Tagebuch oder etwas anderes anlegen.",
      sie: "Noch keine Erinnerungen. Medikamente, Aufgaben und Fragebögen bringen eigene mit; hier können Sie einen Check-in fürs Tagebuch oder etwas anderes anlegen.",
    },
  },
  newReminder: { de: "Neue Erinnerung" },
  what: { de: "Was" },
  text: { de: "Text (für eine eigene Erinnerung)" },
  times: { de: "Uhrzeiten" },
  timeN: { de: "Uhrzeit {n}" },
  onDays: { de: "An diesen Tagen (keiner: jeden Tag)" },
  emailToo: { de: "Auch per E-Mail (ohne Inhalt)" },
  set: { de: "Erinnerung anlegen" },
});
