// The texts of the reading pages of "My data". Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  scrollable: { de: "Verschiebbare Tabelle" },
  previousDay: { de: "Vorheriger Tag" },
  nextDay: { de: "Nächster Tag" },
  today: { de: "Heute" },
  // meals
  meals: { de: "Mahlzeiten" },
  noMeals: {
    de: {
      du: "Keine Einträge im Ernährungstagebuch für diesen Tag. Mahlzeiten kommen aus einem Ernährungstagebuch wie fddb oder YAZIO; verbinde es unter Datenquellen.",
      sie: "Keine Einträge im Ernährungstagebuch für diesen Tag. Mahlzeiten kommen aus einem Ernährungstagebuch wie fddb oder YAZIO; verbinden Sie es unter Datenquellen.",
    },
  },
  meal: { de: "Mahlzeit" },
  fat: { de: "Fett" },
  carbs: { de: "Kohlenhydrate" },
  protein: { de: "Eiweiß" },
  withoutMeal: { de: "Ohne Mahlzeit" },
  wholeDay: { de: "Tag" },
  nutrients: { de: "Nährstoffe (geschätzt)" },
  nutrientsLead: {
    de: {
      du: "Geschätzt aus Nährwerttabellen für {share} % der Energie dieses Tages. Die Werte deines Ernährungstagebuchs gehen vor; dies ergänzt, was es nicht erfasst.",
      sie: "Geschätzt aus Nährwerttabellen für {share} % der Energie dieses Tages. Die Werte Ihres Ernährungstagebuchs gehen vor; dies ergänzt, was es nicht erfasst.",
    },
  },
  howCounted: { de: "So wurde jeder Eintrag gezählt" },
  laterAgain: { de: "Einträge, die noch nicht zugeordnet werden konnten, werden später noch einmal angesehen." },
  nonePlaced: {
    de: "Noch kein Eintrag dieses Tages ließ sich den Nährwerttabellen zuordnen. {brand} sieht sich die Namen später noch einmal an.",
  },
  nutrientSources: {
    de: "Quellen: Bundeslebensmittelschlüssel (BLS) 4.0, Max Rubner-Institut; Ciqual 2025, ANSES. Schätzungen, keine Messungen.",
  },
  // habits
  habits: { de: "Gewohnheiten" },
  habitsLead: {
    de: {
      du: "Aus Habitify. Eingehalten heißt: erledigt, oder bei einer Gewohnheit, die du ablegen willst, vermieden. Ausgelassene Tage zählen nicht.",
      sie: "Aus Habitify. Eingehalten heißt: erledigt, oder bei einer Gewohnheit, die Sie ablegen wollen, vermieden. Ausgelassene Tage zählen nicht.",
    },
  },
  habitsCaption: {
    de: { du: "Deine Gewohnheiten in den letzten sieben Tagen", sie: "Ihre Gewohnheiten in den letzten sieben Tagen" },
  },
  habit: { de: "Gewohnheit" },
  toBreak: { de: "ablegen" },
  completed: { de: "eingehalten" },
  skipped: { de: "ausgelassen" },
  failedDay: { de: "nicht geschafft" },
  inprogress: { de: "offen" },
  notDue: { de: "nicht fällig" },
  habitsWaiting: {
    de: {
      du: "Habitify ist verbunden; deine Gewohnheiten erscheinen nach dem ersten Abruf.",
      sie: "Habitify ist verbunden; Ihre Gewohnheiten erscheinen nach dem ersten Abruf.",
    },
  },
  habitsConnect: {
    de: {
      du: "Gewohnheiten kommen aus Habitify (mit Habitify Pro). Verbinde es unter Datenquellen.",
      sie: "Gewohnheiten kommen aus Habitify (mit Habitify Pro). Verbinden Sie es unter Datenquellen.",
    },
  },
  connectHabitify: { de: "Habitify verbinden" },
  // all entries
  entries: { de: "Alle Einträge" },
  entriesLead: {
    de: {
      du: "Alles, was du selbst eingetragen hast, das Neueste zuerst. Ein Tipp führt dorthin, wo du es ändern kannst.",
      sie: "Alles, was Sie selbst eingetragen haben, das Neueste zuerst. Ein Tipp führt dorthin, wo Sie es ändern können.",
    },
  },
  kindOfEntry: { de: "Art des Eintrags" },
  all: { de: "Alle" },
  noEntries: { de: "Keine Einträge zwischen {start} und {end}." },
  older: { de: "Ältere Einträge" },
});
