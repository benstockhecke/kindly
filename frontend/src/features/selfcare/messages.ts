// The texts of self-care: check-ups, blood pressure, men's health, the sleep diary. Entries that address the
// person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  save: { de: "Speichern" },
  today: { de: "Heute" },
  day: { de: "Tag" },
  goodToKnow: { de: "Gut zu wissen" },
  scrollable: { de: "Verschiebbare Tabelle" },
  tryOut: { de: "Etwas ausprobieren" },
  compares: {
    de: {
      du: "{brand} vergleicht dann deine Tage vor und während der Änderung.",
      sie: "{brand} vergleicht dann Ihre Tage vor und während der Änderung.",
    },
  },
  // check-ups
  checkups: { de: "Vorsorge" },
  birthYear: {
    de: {
      du: "Dein Geburtsjahr, damit {brand} die Vorsorge für dein Alter zeigt:",
      sie: "Ihr Geburtsjahr, damit {brand} die Vorsorge für Ihr Alter zeigt:",
    },
  },
  onlyYou: {
    de: {
      du: "Es ist dasselbe wie in deinem Profil.",
      sie: "Es ist dasselbe wie in Ihrem Profil.",
    },
  },
  vaccinations: { de: "Impfungen" },
  forWomen: { de: "für Frauen" },
  forMen: { de: "für Männer" },
  due: { de: "fällig" },
  noteOrPlan: { de: "Eintragen oder planen" },
  doneOn: { de: "Erledigt am" },
  enter: { de: "Eintragen" },
  remindOn: { de: "Erinnerung an die Terminvereinbarung am" },
  intoCalendar: { de: "In den Kalender" },
  whereFrom: { de: "Woher das kommt" },
  gba: {
    de: {
      du: "Was die gesetzliche Krankenversicherung bezahlt, nach den Richtlinien des Gemeinsamen Bundesausschusses (G-BA), Stand 2025. Deine Ärztin kann dir etwas anderes raten, zum Beispiel früher bei Fällen in der Familie. {brand} beurteilt deine Gesundheit nicht.",
      sie: "Was die gesetzliche Krankenversicherung bezahlt, nach den Richtlinien des Gemeinsamen Bundesausschusses (G-BA), Stand 2025. Ihre Ärztin kann Ihnen etwas anderes raten, zum Beispiel früher bei Fällen in der Familie. {brand} beurteilt Ihre Gesundheit nicht.",
    },
  },
  // blood pressure
  pressure: { de: "Blutdruck" },
  enterMeasurement: { de: "Messung eintragen" },
  when: { de: "Wann" },
  inMorning: { de: "morgens" },
  inEvening: { de: "abends" },
  upper1: { de: "1. oberer Wert" },
  lower1: { de: "1. unterer Wert" },
  upper2: { de: "2. oberer Wert" },
  lower2: { de: "2. unterer Wert" },
  anotherDay: { de: "Anderer Tag" },
  howToMeasure: {
    de: { du: "So misst du richtig", sie: "So messen Sie richtig" },
  },
  measuring: {
    de: "Fünf Minuten ruhig sitzen, angelehnt, die Manschette in Herzhöhe am Oberarm. Zweimal messen, eine Minute Abstand. Für eine Messwoche: sieben Tage, morgens vor Medikamenten und Frühstück und abends vor dem Abendessen. Der erste Tag zählt nicht, dann gilt der Mittelwert.",
  },
  sevenDays: {
    de: { du: "Deine letzten sieben Tage", sie: "Ihre letzten sieben Tage" },
  },
  morning: { de: "Morgens" },
  evening: { de: "Abends" },
  noReadings: { de: "In den letzten sieben Tagen noch keine Messungen." },
  guideline: {
    de: {
      du: "Die Leitlinien werten einen zu Hause gemessenen Mittelwert ab 135/85 mmHg als erhöht. {brand} beurteilt deine Werte nicht: Sprich mit deiner Ärztin darüber, besonders wenn sie oft erhöht sind.",
      sie: "Die Leitlinien werten einen zu Hause gemessenen Mittelwert ab 135/85 mmHg als erhöht. {brand} beurteilt Ihre Werte nicht: Sprechen Sie mit Ihrer Ärztin darüber, besonders wenn sie oft erhöht sind.",
    },
  },
  notJudged: {
    de: {
      du: "{brand} beurteilt deine Werte nicht: Sprich mit deiner Ärztin darüber, was sie für dich bedeuten.",
      sie: "{brand} beurteilt Ihre Werte nicht: Sprechen Sie mit Ihrer Ärztin darüber, was sie für Sie bedeuten.",
    },
  },
  lastWeeks: { de: "Die letzten Wochen" },
  // men's health
  men: { de: "Männergesundheit" },
  upAtNight: { de: "Nachts zum Wasserlassen aufgestanden" },
  passingWater: { de: "Beim Wasserlassen (optional)" },
  desireErection: {
    de: { du: "Lust und Erektion (nur für dich)", sie: "Lust und Erektion (nur für Sie)" },
  },
  desire: { de: "Lust auf Sex" },
  erection: { de: "Erektion fest genug" },
  fourWeeks: { de: "Die letzten vier Wochen" },
  nothingYet: { de: "Noch nichts eingetragen." },
  menKnow: {
    de: "Öfter nachts aufstehen, ein schwächerer Strahl oder Erektionsprobleme werden ab etwa 45 häufiger. Sie können harmlose Gründe haben, aber auch auf die Prostata, Diabetes oder Herz und Gefäße hinweisen: beim nächsten Check-up ansprechen. Ab 45 bezahlt die gesetzliche Krankenkasse eine jährliche Prostatauntersuchung.",
  },
  // the sleep diary
  sleep: { de: "Schlafstörungen" },
  lastNight: { de: "Letzte Nacht" },
  bed: { de: "Ins Bett gegangen" },
  latency: { de: "Minuten bis zum Einschlafen" },
  awake: { de: "Minuten wach in der Nacht" },
  wake: { de: "Aufgewacht" },
  up: { de: "Aufgestanden" },
  howSlept: {
    de: { du: "Wie hast du geschlafen?", sie: "Wie haben Sie geschlafen?" },
  },
  estimates: {
    de: {
      du: "Schätzungen reichen; schau dafür nachts nicht auf die Uhr.",
      sie: "Schätzungen reichen; schauen Sie dafür nachts nicht auf die Uhr.",
    },
  },
  twoWeeks: { de: "Die letzten zwei Wochen" },
  ofTimeInBed: {
    de: { du: "deiner Zeit im Bett geschlafen", sie: "Ihrer Zeit im Bett geschlafen" },
  },
  whatNumbers: { de: "Was die Zahlen bedeuten" },
  efficiency: {
    de: {
      du: "Die Schlafeffizienz ist der Anteil der Zeit im Bett, in dem du schläfst. Ratgeber zu gesundem Schlaf nennen etwa 85 Prozent: weniger wache Zeit im Bett macht den Schlaf tiefer und ruhiger. Eine feste Aufstehzeit stellt die innere Uhr.",
      sie: "Die Schlafeffizienz ist der Anteil der Zeit im Bett, in dem Sie schlafen. Ratgeber zu gesundem Schlaf nennen etwa 85 Prozent: weniger wache Zeit im Bett macht den Schlaf tiefer und ruhiger. Eine feste Aufstehzeit stellt die innere Uhr.",
    },
  },
  enterNights: {
    de: {
      du: "Trag ein paar Nächte ein: Nach einer Woche zeigt das Tagebuch, wie viel deiner Zeit im Bett du schläfst.",
      sie: "Tragen Sie ein paar Nächte ein: Nach einer Woche zeigt das Tagebuch, wie viel Ihrer Zeit im Bett Sie schlafen.",
    },
  },
  stepsThatHelp: { de: "Schritte, die helfen" },
  step1: {
    de: {
      du: "Steh jeden Tag zur selben Zeit auf, auch am Wochenende.",
      sie: "Stehen Sie jeden Tag zur selben Zeit auf, auch am Wochenende.",
    },
  },
  step2: {
    de: {
      du: "Geh erst ins Bett, wenn du schläfrig bist, nicht nur müde.",
      sie: "Gehen Sie erst ins Bett, wenn Sie schläfrig sind, nicht nur müde.",
    },
  },
  step3: {
    de: {
      du: "Nutze das Bett nur zum Schlafen (und für Sex): kein Handy, keine Filme, kein Grübeln.",
      sie: "Nutzen Sie das Bett nur zum Schlafen (und für Sex): kein Handy, keine Filme, kein Grübeln.",
    },
  },
  step4: {
    de: {
      du: "Wenn du länger als etwa zwanzig Minuten wach liegst, steh auf, tu bei gedämpftem Licht etwas Ruhiges und geh zurück, wenn du schläfrig bist.",
      sie: "Wenn Sie länger als etwa zwanzig Minuten wach liegen, stehen Sie auf, tun Sie bei gedämpftem Licht etwas Ruhiges und gehen Sie zurück, wenn Sie schläfrig sind.",
    },
  },
  step5: { de: "Kein Kaffee nach Mittag, abends wenig Alkohol, ein dunkles, kühles Schlafzimmer." },
  habits: {
    de: {
      du: "Diese Gewohnheiten werden in Ratgebern zu gesundem Schlaf empfohlen. Wenn du über Wochen schlecht schläfst, laut schnarchst oder Atemaussetzer bemerkst, sprich mit deiner Ärztin oder deinem Arzt.",
      sie: "Diese Gewohnheiten werden in Ratgebern zu gesundem Schlaf empfohlen. Wenn Sie über Wochen schlecht schlafen, laut schnarchen oder Atemaussetzer bemerken, sprechen Sie mit Ihrer Ärztin oder Ihrem Arzt.",
    },
  },
});
