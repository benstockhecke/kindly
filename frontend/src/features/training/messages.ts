// The texts of the trainings' page. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Trainings" },
  intro: {
    de: "Trainings, die mehrere Datenquellen gleichzeitig aufgezeichnet haben (zum Beispiel Hevy und die Uhr), werden zusammen gezeigt.",
  },
  loading: { de: "Die Trainings werden geladen …" },
  failed: { de: "Die Trainings konnten nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  none: { de: "Noch keine Trainings." },
  load: { de: "Trainingsbelastung" },
  fitness42: { de: "Fitness (42 Tage)" },
  fatigue7: { de: "Ermüdung (7 Tage)" },
  form: { de: "Form" },
  loadChart: { de: "Fitness und Ermüdung über 90 Tage" },
  fitness: { de: "Fitness" },
  fatigue: { de: "Ermüdung" },
  days90: { de: "90 Tage" },
  byMinutes: {
    de: "Gemessen in Trainingsminuten, weil keine Datenquelle eine Trainingslast liefert; eine Stunde Spazieren zählt wie eine Stunde Intervalle.",
  },
  byGarmin: { de: "Gemessen an Garmins Trainingslast." },
  banister: { de: "Exponentiell gewichtete Mittel über 42 und 7 Tage (Banister); Form ist Fitness minus Ermüdung." },
  linkingNote: { de: "Aufzeichnungen derselben Zeit werden mit dem Verfahren „{name}“ (Version {version}) verknüpft." },
  changeMethod: { de: "Verfahren ändern" },
  severalSources: { de: "mehrere Datenquellen" },
  correct: { de: "Korrigieren" },
  twoPieces: { de: "Ein Training in zwei Stücken aufgezeichnet, z. B. nach einer Pause?" },
  joinBefore: { de: "Mit dem Eintrag davor als eins zählen ({day}, {start}–{end})" },
  notThisTraining: { de: "Gehört eine Aufzeichnung nicht zu diesem Training?" },
  takeOut: { de: "Herausnehmen: {source} {start}–{end}" },
  joined: {
    de: {
      du: "Wird ab jetzt als eins gezeigt. Unter „Korrigieren“ kannst du eine Aufzeichnung wieder herausnehmen.",
      sie: "Wird ab jetzt als eins gezeigt. Unter „Korrigieren“ können Sie eine Aufzeichnung wieder herausnehmen.",
    },
  },
  separated: { de: "Die Aufzeichnung wird ab jetzt für sich gezeigt." },
  changeFailed: { de: "Die Änderung wurde nicht gespeichert. Bitte noch einmal versuchen." },
});
