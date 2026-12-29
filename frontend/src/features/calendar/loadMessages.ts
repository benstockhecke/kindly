// The texts of "never load" on the calendar page. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Zählt nicht als Belastung" },
  lead: {
    de: {
      du: "Termine, deren Titel so beginnt, zählen nicht dazu, wie voll dein Tag ist, z. B. tägliche Routinen wie Duschen oder die Abendroutine. Sie halten ihre Zeit trotzdem frei. Dein Assistent und dein persönlicher Assistent können die Liste auf dein Wort ändern.",
      sie: "Termine, deren Titel so beginnt, zählen nicht dazu, wie voll Ihr Tag ist, z. B. tägliche Routinen wie Duschen oder die Abendroutine. Sie halten ihre Zeit trotzdem frei. Ihr Assistent und Ihr persönlicher Assistent können die Liste auf Ihr Wort ändern.",
    },
  },
  none: { de: "Noch nichts eingetragen." },
  failed: { de: "Die Liste konnte nicht geladen werden." },
  add: { de: "Titelanfang hinzufügen (mehrere mit Komma)" },
  example: { de: "z. B. Duschen, Abendroutine" },
  save: { de: "Hinzufügen" },
  remove: { de: "„{word}“ entfernen" },
  byAssistant: { de: "vom Assistenten" },
  byPlanner: { de: "vom persönlichen Assistenten" },
  full: {
    de: {
      du: "Die Liste ist voll. Entferne erst einen Eintrag.",
      sie: "Die Liste ist voll. Entfernen Sie erst einen Eintrag.",
    },
  },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
});
