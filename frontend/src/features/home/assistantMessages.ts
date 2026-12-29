// The texts of the assistant's widgets on the start page (ADR-0176).
import { defineMessages } from "../../app/i18n";

export const assistantMessages = defineMessages({
  notReady: {
    de: {
      du: "Der Assistent braucht erst deinen API-Schlüssel und deine Zustimmung.",
      sie: "Der Assistent braucht erst Ihren API-Schlüssel und Ihre Zustimmung.",
    },
  },
  settings: { de: "Einstellungen des Assistenten" },
  placeholder: { de: "Frag den Assistenten …" },
  send: { de: "Senden" },
  stop: { de: "Stopp" },
  stopped: { de: "Gestoppt." },
  doneCalendar: { de: "Im Kalender erledigt:" },
  enterSends: { de: "Mit Enter senden (Umschalt+Enter: neue Zeile)" },
  answer: { de: "Antworten" },
  thinking: { de: "Der Assistent denkt nach …" },
  failed: { de: "Das hat nicht geklappt. Bitte noch einmal." },
  empty: {
    de: {
      du: "Frag etwas zu deinen Daten, deinem Tag oder deinen Zielen.",
      sie: "Fragen Sie etwas zu Ihren Daten, Ihrem Tag oder Ihren Zielen.",
    },
  },
  you: { de: { du: "Du", sie: "Sie" } },
  assistant: { de: "Assistent" },
  proposal: { de: "Bestätigen im Chat unten rechts." },
  boardEmpty: {
    de: {
      du: "Hier legt der Assistent ab, was du auf einen Blick sehen sollst: Empfehlungen, Erinnerungen, eine Frage.",
      sie: "Hier legt der Assistent ab, was Sie auf einen Blick sehen sollen: Empfehlungen, Erinnerungen, eine Frage.",
    },
  },
  boardHow: {
    de: {
      du: "Er füllt es bei der morgendlichen Analyse, im Chat, wenn du ihn darum bittest, und von sich aus, wenn „Darf sich von selbst melden“ an ist.",
      sie: "Er füllt es bei der morgendlichen Analyse, im Chat, wenn Sie ihn darum bitten, und von sich aus, wenn „Darf sich von selbst melden“ an ist.",
    },
  },
  boardAt: { de: "Stand {when}" },
});
