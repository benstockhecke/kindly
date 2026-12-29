// The texts of the skills kit, the breathing exercise, the crisis plan and the activities. Entries that address
// the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notSaved: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  save: { de: "Speichern" },
  change: { de: "Ändern" },
  // the skills kit
  kitTitle: { de: "Mein Skillskoffer" },
  kitLead: {
    de: {
      du: "Deine eigene Sammlung der Skills, die bei dir wirken, nach Höhe der Anspannung: Je höher sie ist, desto mehr muss ein Skill über den Körper wirken. Der Koffer wächst aus Erfahrung: Notiere im Tagebuch, welche Skills du genutzt hast und ob sie geholfen haben, dann schlägt {brand} vor, was in deinen Koffer gehört.",
      sie: "Ihre eigene Sammlung der Skills, die bei Ihnen wirken, nach Höhe der Anspannung: Je höher sie ist, desto mehr muss ein Skill über den Körper wirken. Der Koffer wächst aus Erfahrung: Notieren Sie im Tagebuch, welche Skills Sie genutzt haben und ob sie geholfen haben, dann schlägt {brand} vor, was in Ihren Koffer gehört.",
    },
  },
  fromExperience: {
    de: { du: "Aus deiner Erfahrung", sie: "Aus Ihrer Erfahrung" },
  },
  helpedOften: {
    de: { du: "hat dir schon mehrmals geholfen.", sie: "hat Ihnen schon mehrmals geholfen." },
  },
  intoKit: { de: "In den Koffer" },
  intoKitNamed: { de: "In den Koffer: {name}" },
  helpedRarely: {
    de: {
      du: "hat dir bisher selten geholfen. Behalte ihn, probiere ihn anders aus oder nimm ihn heraus.",
      sie: "hat Ihnen bisher selten geholfen. Behalten Sie ihn, probieren Sie ihn anders aus oder nehmen Sie ihn heraus.",
    },
  },
  outOfKit: { de: "Aus dem Koffer nehmen" },
  outOfKitNamed: { de: "Aus dem Koffer nehmen: {name}" },
  inYourKit: {
    de: { du: "In deinem Koffer", sie: "In Ihrem Koffer" },
  },
  kitEmpty: {
    de: {
      du: "Dein Koffer ist noch leer. Probiere Skills aus der Liste unten aus und notiere im Tagebuch, ob sie geholfen haben; was dir hilft, wird hier vorgeschlagen. Du kannst einen Skill auch gleich hineinlegen.",
      sie: "Ihr Koffer ist noch leer. Probieren Sie Skills aus der Liste unten aus und notieren Sie im Tagebuch, ob sie geholfen haben; was Ihnen hilft, wird hier vorgeschlagen. Sie können einen Skill auch gleich hineinlegen.",
    },
  },
  toBreathing: { de: "Zur Atemübung" },
  counted: {
    de: {
      du: "Gezählt aus deinem Tagebuch der letzten zwölf Monate. Hast du mehrere Skills auf einmal genutzt, zählt die Bewertung für jeden davon.",
      sie: "Gezählt aus Ihrem Tagebuch der letzten zwölf Monate. Haben Sie mehrere Skills auf einmal genutzt, zählt die Bewertung für jeden davon.",
    },
  },
  allSkills: { de: "Alle Skills" },
  done: { de: "Fertig" },
  editList: { de: "Liste bearbeiten" },
  inKit: { de: "im Koffer" },
  removeFromList: { de: "Aus der Liste entfernen" },
  removeNamed: { de: "Aus der Liste entfernen: {name}" },
  noSkills: { de: "Für diesen Bereich noch keine Skills." },
  addOwn: { de: "Eigenen Skill hinzufügen" },
  ownExample: { de: "z. B. laute Musik hören" },
  skill: { de: "Skill" },
  level: { de: "Bereich der Anspannung" },
  add: { de: "Hinzufügen" },
  limits: { de: "Grenzen der Anspannungsstufen" },
  limitsNow: { de: "mittel ab {mid}, hoch ab {high}" },
  midFrom: { de: "Mittlere Anspannung ab" },
  highFrom: { de: "hohe Anspannung ab" },
  saveLimits: { de: "Grenzen speichern" },
  limitsHint: {
    de: {
      du: "Passe sie an das an, was du bei dir bemerkst, am besten mit deiner Therapeutin oder deinem Therapeuten.",
      sie: "Passen Sie sie an das an, was Sie bei sich bemerken, am besten mit Ihrer Therapeutin oder Ihrem Therapeuten.",
    },
  },
  ownTexts: { de: "Die Texte sind eigene Kurzbeschreibungen von {brand}. Sie ersetzen kein Skills-Training." },
  // the breathing exercise
  breatheSlowly: { de: "Langsam atmen" },
  breatheLead: {
    de: {
      du: "Atme ein, während der Kreis wächst, und aus, während er schrumpft: etwa sechs Atemzüge pro Minute. So langsames Atmen beruhigt das Herz; Studien zeigen das während und direkt nach der Übung und stärker bei regelmäßiger Übung.",
      sie: "Atmen Sie ein, während der Kreis wächst, und aus, während er schrumpft: etwa sechs Atemzüge pro Minute. So langsames Atmen beruhigt das Herz; Studien zeigen das während und direkt nach der Übung und stärker bei regelmäßiger Übung.",
    },
  },
  breatheHint: {
    de: {
      du: "Zwei bis fünf Minuten reichen. Wird dir schwindelig, atme wieder normal.",
      sie: "Zwei bis fünf Minuten reichen. Wird Ihnen schwindelig, atmen Sie wieder normal.",
    },
  },
  // the crisis plan
  crisisTitle: { de: "Mein Krisenplan" },
  crisisLead: {
    de: {
      du: "Schreib ihn an einem guten Tag auf, am besten mit deiner Therapeutin oder deinem Therapeuten; lies ihn, wenn es schwierig wird, Schritt für Schritt von oben nach unten. Nur du siehst ihn.",
      sie: "Schreiben Sie ihn an einem guten Tag auf, am besten mit Ihrer Therapeutin oder Ihrem Therapeuten; lesen Sie ihn, wenn es schwierig wird, Schritt für Schritt von oben nach unten. Nur Sie sehen ihn.",
    },
  },
  helpAnyTime: { de: "Hilfe zu jeder Zeit" },
  telefonseelsorge: { de: "Telefonseelsorge, kostenlos, Tag und Nacht:" },
  onCall: { de: "Ärztlicher Bereitschaftsdienst:" },
  emergency: { de: "Notruf:" },
  crisisKitEmpty: {
    de: {
      du: "Dein Skillskoffer ist noch leer. Leg die Skills hinein, die dir helfen; dann stehen sie hier.",
      sie: "Ihr Skillskoffer ist noch leer. Legen Sie die Skills hinein, die Ihnen helfen; dann stehen sie hier.",
    },
  },
  changeKit: { de: "Skillskoffer bearbeiten" },
  myContacts: { de: "Meine Kontakte" },
  chooseContacts: {
    de: {
      du: "Kontakte für den Krisenplan wählst du im Adressbuch",
      sie: "Kontakte für den Krisenplan wählen Sie im Adressbuch",
    },
  },
  toPrint: { de: "Zum Ausdrucken: die Druckfunktion des Browsers nutzen." },
  storedEncrypted: {
    de: "{brand} löst keinen Alarm aus.",
  },
  crisisUnreadable: { de: "Der Krisenplan lässt sich nicht lesen (Schlüssel fehlt)." },
  // the activities
  activities: { de: "Aktivitäten" },
  activitiesLead: {
    de: {
      du: "Plane kleine, machbare Dinge, keine großen. Halte danach fest, wie viel Freude und Erfolgsgefühl sie gebracht haben. Über die Wochen siehst du, was dir guttut.",
      sie: "Planen Sie kleine, machbare Dinge, keine großen. Halten Sie danach fest, wie viel Freude und Erfolgsgefühl sie gebracht haben. Über die Wochen sehen Sie, was Ihnen guttut.",
    },
  },
  planSomething: { de: "Etwas planen" },
  activityExample: { de: "z. B. 10 Minuten in der Sonne spazieren" },
  activity: { de: "Aktivität" },
  day: { de: "Tag" },
  lifeArea: { de: "Lebensbereich" },
  lifeAreaOptional: { de: "Lebensbereich (optional)" },
  plan: { de: "Planen" },
  due: { de: "Anstehend" },
  pleasure: { de: "Freude" },
  mastery: { de: "Erfolgsgefühl" },
  didNotHappen: { de: "Hat nicht geklappt" },
  remove: { de: "Entfernen" },
  nothingDue: { de: "Nichts steht an." },
  comingUp: { de: "Demnächst" },
  lastDays: { de: "Letzte Tage" },
  notHappened: { de: "hat nicht geklappt" },
});
