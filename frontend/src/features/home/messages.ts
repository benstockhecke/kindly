// The texts of the start page. Entries that address the person carry both forms.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Übersicht" },
  loading: { de: "Die Übersicht wird geladen …" },
  failed: { de: "Die Übersicht konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  whatHelps: {
    de: { du: "Was dir helfen kann", sie: "Was Ihnen helfen kann" },
  },
  todayNothing: { de: "Für heute ist nichts geplant." },
  suggested: { de: "vorgeschlagen" },
  markDone: { de: "fertig" },
  doneFailed: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  calendar: { de: "Kalender" },
  diary: { de: "Tagebuch" },
  myPlan: { de: "Mein Plan" },
  described: { de: "Beschrieben, nicht erklärt." },
  cameTogether: { de: "Das heißt nur, dass beides zusammen vorkam, nicht, dass das eine das andere bewirkt." },
  alsoSame: { de: "{names} genauso (sie laufen im Gleichschritt)." },
  patternsUpdating: { de: "{brand} sucht gerade nach Mustern. Das dauert etwa eine Minute." },
  patternsNone: { de: "Kein auffälliges Muster gefunden." },
  patternsAll: { de: "Alle Muster" },
  trendsMineNone: {
    de: {
      du: "Du beobachtest noch keinen Trend. Wähle Werte im Tab „Trends“.",
      sie: "Sie beobachten noch keinen Trend. Wählen Sie Werte im Tab „Trends“.",
    },
  },
  trendsUpdating: { de: "{brand} sucht gerade nach Trends. Das dauert etwa eine Minute." },
  trendsNone: { de: "Heute kein deutlicher Trend." },
  trendsAll: { de: "Alle Trends" },
  sleepUpdating: {
    de: {
      du: "{brand} berechnet gerade, wie regelmäßig du schläfst. Das dauert etwa eine Minute.",
      sie: "{brand} berechnet gerade, wie regelmäßig Sie schlafen. Das dauert etwa eine Minute.",
    },
  },
  sleepNone: { de: "Noch keine aufgezeichneten Nächte." },
  details: { de: "Details" },
  whoMaySee: {
    de: { du: "Wer deine Daten sehen darf", sie: "Wer Ihre Daten sehen darf" },
  },
  looked: { de: "zuletzt vor {when} angesehen" },
  notLooked: { de: "hat noch nicht hineingeschaut" },
  until: { de: "bis {day}" },
  sharesNone: {
    de: { du: "Niemand: Du teilst nichts.", sie: "Niemand: Sie teilen nichts." },
  },
  sharedWithMe: {
    de: { du: "Mit dir geteilt", sie: "Mit Ihnen geteilt" },
  },
  manageShares: { de: "Freigaben verwalten" },
  newestFrom: { de: "neueste Werte vom {day}" },
  dataPresent: { de: "Daten vorhanden" },
  waitingFirst: { de: "wartet auf die ersten Daten" },
  noDataYet: { de: "noch keine Daten" },
  lastImport: { de: "letzter Import vor {when}" },
  sourcesNone: { de: "Noch keine Datenquelle verbunden." },
  sources: { de: "Datenquellen" },
  againstWeek: { de: "gegenüber der Woche davor" },
  toWatch: { de: "Im Blick behalten" },
  wentWell: { de: "Was gut lief" },
  reviewNeeds: { de: "Für einen Rückblick braucht {brand} in beiden Wochen Werte an mindestens vier Tagen." },
  moreInDiary: { de: "Mehr im Tagebuch" },
  save: { de: "Speichern" },
  saveFailed: { de: "Das wurde nicht gespeichert. Bitte noch einmal versuchen." },
  labValue: { de: "Laborwert" },
  value: { de: "Wert" },
  date: { de: "Datum" },
  profileLacks: {
    de: {
      du: "Damit {brand} das Körperfett berechnen kann, fehlt in deinem Profil: {what}.",
      sie: "Damit {brand} das Körperfett berechnen kann, fehlt in Ihrem Profil: {what}.",
    },
  },
  profile: { de: "Profil" },
  navy: { de: "{brand} berechnet daraus das Körperfett (nach der Formel der US-Marine)." },
  jacksonPollock: { de: "{brand} berechnet das Körperfett mit der Jackson-Pollock-Formel." },
  previousDay: { de: "Vorheriger Tag" },
  nextDay: { de: "Nächster Tag" },
  today: { de: "Heute" },
  tapSore: {
    de: {
      du: "Tippe, wo du Muskelkater hast; nochmal tippen für stärker.",
      sie: "Tippen Sie, wo Sie Muskelkater haben; nochmal tippen für stärker.",
    },
  },
  bodyFrom: { de: "Körper von {side}" },
  trainedYesterday: { de: "gestern trainiert" },
  asList: { de: "Als Liste" },
  entered: {
    de: {
      du: "Eingetragen am {at}; du kannst es noch ändern.",
      sie: "Eingetragen am {at}; Sie können es noch ändern.",
    },
  },
  nothingEntered: { de: "Für diesen Tag noch nichts eingetragen." },
  customize: { de: "Seite anpassen" },
  done: { de: "Fertig" },
  howMuchDetail: { de: "Wie viel Detail" },
  view: { de: "Ansicht" },
  simple: { de: "einfach" },
  detailed: { de: "ausführlich" },
  fixedHint: {
    de: {
      du: "Die einfache Ansicht zeigt eine feste Seite. Wähle „ausführlich“, um Widgets hinzuzufügen, zu verschieben und in der Größe zu ändern.",
      sie: "Die einfache Ansicht zeigt eine feste Seite. Wählen Sie „ausführlich“, um Widgets hinzuzufügen, zu verschieben und in der Größe zu ändern.",
    },
  },
  addWidget: { de: "Widget hinzufügen" },
  closeGaps: { de: "Lücken schließen" },
  closeGapsHint: { de: "Alle Widgets rücken nach oben, so weit Platz ist." },
  editHint: {
    de: {
      du: "Zieh ein Widget an seiner Leiste, ändere seine Größe an der Ecke unten rechts. Kleiner als sein Inhalt wird es nie; gleich viele Zeilen machen ähnliche Widgets gleich hoch. Pfeile und Größe findest du auch unter dem Zahnrad, entfernen mit ×. Jede Änderung wird sofort gespeichert.",
      sie: "Ziehen Sie ein Widget an seiner Leiste, ändern Sie seine Größe an der Ecke unten rechts. Kleiner als sein Inhalt wird es nie; gleich viele Zeilen machen ähnliche Widgets gleich hoch. Pfeile und Größe finden Sie auch unter dem Zahnrad, entfernen mit ×. Jede Änderung wird sofort gespeichert.",
    },
  },
  narrowHint: {
    de: {
      du: "Die Anordnung auf dem großen Bildschirm änderst du dort; hier kannst du Widgets hinzufügen, mit ⚙ einstellen, mit × entfernen und ihre Reihenfolge auf dem Handy festlegen.",
      sie: "Die Anordnung auf dem großen Bildschirm ändern Sie dort; hier können Sie Widgets hinzufügen, mit ⚙ einstellen, mit × entfernen und ihre Reihenfolge auf dem Handy festlegen.",
    },
  },
  chooseOne: {
    de: {
      du: "Wähle eines aus: Es erscheint oben auf deiner Seite.",
      sie: "Wählen Sie eines aus: Es erscheint oben auf Ihrer Seite.",
    },
  },
  alreadyThere: {
    de: {
      du: "bereits auf deiner Seite, ein weiteres ist möglich",
      sie: "bereits auf Ihrer Seite, ein weiteres ist möglich",
    },
  },
  close: { de: "Schließen" },
  remove: { de: "Entfernen" },
  up: { de: "Nach oben" },
  down: { de: "Nach unten" },
  left: { de: "Nach links" },
  right: { de: "Nach rechts" },
  wider: { de: "Breiter" },
  narrower: { de: "Schmaler" },
  taller: { de: "Höher" },
  shorter: { de: "Niedriger" },
  placed: { de: "{name}: Zeile {row}, Spalte {column}, {width} Spalten breit" },
  added: {
    de: {
      du: "„{name}“ steht jetzt oben auf deiner Seite. Zieh es an seiner Leiste an einen anderen Platz oder tippe auf „Fertig“.",
      sie: "„{name}“ steht jetzt oben auf Ihrer Seite. Ziehen Sie es an seiner Leiste an einen anderen Platz oder tippen Sie auf „Fertig“.",
    },
  },
  layoutFailed: {
    de: {
      du: "Konnte nicht gespeichert werden. Bitte lade die Seite neu.",
      sie: "Konnte nicht gespeichert werden. Bitte laden Sie die Seite neu.",
    },
  },
  settings: { de: "Einstellungen" },
  cancel: { de: "Abbrechen" },
  noSettings: { de: "Dieses Widget hat keine Einstellungen." },
  settingsFailed: { de: "Die Einstellungen wurden nicht gespeichert. Bitte noch einmal versuchen." },
  sValue: { de: "Wert" },
  sValueN: { de: "Wert {n}" },
  sSmallChart: { de: "Kleines Diagramm über" },
  sDays: { de: "{n} Tage" },
  sKind: { de: "Art" },
  sPeriod: { de: "Zeitraum" },
  sSmoothing: { de: "Glättung" },
  sSmoothOff: { de: "aus (Tageswerte)" },
  sGroup: { de: "Kästen und Zeilen" },
  sSums: { de: "Tabelle: Summen für Werte, die sich addieren" },
  sLag: { de: "Y gemessen" },
  sLayers: { de: "Ebenen über den Werten" },
  sMovingAverages: { de: "Gleitende Mittelwerte (bis zu zwei)" },
  sTrendLine: { de: "Trendgerade" },
  sTrendCurve: { de: "Trendkurve" },
  sXY: { de: "X gegen Y: Wert 1 ist X, Wert 2 ist Y. Kalender und Muster zeigen Wert 1." },
  sChart: { de: "Diagramm" },
  sNoBoardChart: {
    de: { du: "Du hast noch keinen Analyse-Tab mit Diagramm.", sie: "Sie haben noch keinen Analyse-Tab mit Diagramm." },
  },
  sHowMany: { de: "Wie viele" },
  sWhichTrends: { de: "Welche Trends" },
  sStriking: { de: "Deutliche Trends des Tages" },
  sWatched: { de: "Beobachtete Trends" },
  sWhichSlider: { de: "Welcher Regler" },
  sNoNormal: { de: "Für keinen der Werte mit üblichem Bereich gibt es schon Daten." },
  sAnalysis: { de: "Analyse" },
  sNoRuns: {
    de: { du: "Du hast noch keine Analyse selbst gestartet.", sie: "Sie haben noch keine Analyse selbst gestartet." },
  },
  sWhatToEnter: { de: "Was eingeben" },
  sSearchEntries: { de: "Weitere Werte suchen" },
  sIllnessFields: { de: "Welche Felder" },
  sIllnessFieldsHint: { de: "Höchstens drei, damit die Kachel klein bleibt." },
  sNothingFound: { de: "Nichts gefunden." },
  illnessLoading: { de: "Wird geladen …" },
  illnessTap: { de: "Antippen macht es stärker: leicht, mittel, stark, dann wieder keine." },
  illnessTemperature: { de: "Temperatur (°C)" },
  illnessMore: { de: "Mehr unter Akute Beschwerden" },
  illnessOff: {
    de: {
      du: "„Akute Beschwerden“ ist ausgeschaltet. Du schaltest es in den Einstellungen unter „Themen und Funktionen“ ein.",
      sie: "„Akute Beschwerden“ ist ausgeschaltet. Sie schalten es in den Einstellungen unter „Themen und Funktionen“ ein.",
    },
  },
  positionAndSize: { de: "Position und Größe" },
  position: { de: "Position" },
  size: { de: "Größe" },
  dirUp: { de: "nach oben" },
  dirDown: { de: "nach unten" },
  dirLeft: { de: "nach links" },
  dirRight: { de: "nach rechts" },
  introTitle: {
    de: { du: "Was du wo findest", sie: "Was Sie wo finden" },
  },
  introToday: { de: "Heute" },
  introTodayText: {
    de: { du: "Was heute ansteht und wie deine Werte liegen.", sie: "Was heute ansteht und wie Ihre Werte liegen." },
  },
  introTopics: { de: "Meine Themen" },
  introTopicsText: {
    de: {
      du: "Eine Seite für jedes Thema, das du gewählt hast, etwa Schlaf oder Blutdruck.",
      sie: "Eine Seite für jedes Thema, das Sie gewählt haben, etwa Schlaf oder Blutdruck.",
    },
  },
  introEnter: { de: "Eintragen" },
  introEnterText: { de: "Werte, Tagebuch und Mahlzeiten von Hand." },
  introData: { de: "Meine Daten" },
  introDataText: {
    de: {
      du: "Alles, was hereinkommt: was deine Geräte gemessen haben, und was du selbst eingetragen hast, etwa Tagebuch und Fragebögen.",
      sie: "Alles, was hereinkommt: was Ihre Geräte gemessen haben, und was Sie selbst eingetragen haben, etwa Tagebuch und Fragebögen.",
    },
  },
  introInsights: { de: "Auswertungen" },
  introInsightsText: {
    de: {
      du: "Was {brand} in deinen Daten findet: Zusammenhänge, Trends, Muster und deine Selbstversuche.",
      sie: "Was {brand} in Ihren Daten findet: Zusammenhänge, Trends, Muster und Ihre Selbstversuche.",
    },
  },
  introPlan: { de: "Plan" },
  introPlanText: { de: "Kalender, Aufgaben, Ziele und Erinnerungen." },
  introMenu: { de: "Mehr" },
  introMenuText: {
    de: {
      du: "Deine Medikamente und Nahrungsergänzung, deine Unterlagen (Dokumente, Mitbringbogen, Notfallpass), Menschen, die deine Daten sehen dürfen, und die Einstellungen. Nachrichten stehen oben als Symbol.",
      sie: "Ihre Medikamente und Nahrungsergänzung, Ihre Unterlagen (Dokumente, Mitbringbogen, Notfallpass), Menschen, die Ihre Daten sehen dürfen, und die Einstellungen. Nachrichten stehen oben als Symbol.",
    },
  },
  gotIt: { de: "Verstanden" },
  newsOne: { de: "Neu in {v}: {n} Änderung" },
  newsMany: { de: "Neu in {v}: {n} Änderungen" },
  newsMissing: {
    de: { du: "Klappt etwas nicht, oder fehlt dir etwas?", sie: "Klappt etwas nicht, oder fehlt Ihnen etwas?" },
  },
  tellUs: {
    de: { du: "Sag es uns", sie: "Sagen Sie es uns" },
  },
  hideNews: { de: "Bis zum nächsten Update ausblenden" },
  chartTwo: { de: "X gegen Y braucht zwei Werte: der erste ist X, der zweite Y." },
  chartChoose: {
    de: { du: "Wähle in den Einstellungen Werte aus.", sie: "Wählen Sie in den Einstellungen Werte aus." },
  },
  chartBoard: {
    de: {
      du: "Wähle in den Einstellungen ein Diagramm aus einem deiner Analyse-Tabs.",
      sie: "Wählen Sie in den Einstellungen ein Diagramm aus einem Ihrer Analyse-Tabs.",
    },
  },
  rangeChart: { de: "7-Tage-Mittel und üblicher Bereich" },
  showCourse: { de: "Verlauf ansehen" },
  rangeUpdating: {
    de: {
      du: "{brand} berechnet gerade deinen üblichen Bereich. Das dauert etwa eine Minute.",
      sie: "{brand} berechnet gerade Ihren üblichen Bereich. Das dauert etwa eine Minute.",
    },
  },
  rangeNone: { de: "Für diesen Wert gibt es noch keinen üblichen Bereich: Er braucht einige Wochen Werte." },
  connectionsUpdating: { de: "{brand} sucht gerade nach Zusammenhängen. Das dauert etwa eine Minute." },
  connectionsNone: { de: "Noch kein Zusammenhang, der einen genaueren Blick lohnt." },
  connectionsAll: { de: "Alle Zusammenhänge" },
  analysisChoose: {
    de: {
      du: "Wähle in den Einstellungen eine selbst gestartete Analyse. Starten kannst du sie auf der Analyseseite.",
      sie: "Wählen Sie in den Einstellungen eine selbst gestartete Analyse. Starten können Sie sie auf der Analyseseite.",
    },
  },
  wholeAnalysis: { de: "Ganze Analyse" },
  valueEmpty: { de: "Kein Wert gewählt oder noch keine Daten." },
  but: { de: "aber" },
  oneDay: { de: "{n} Tag" },
  days: { de: "{n} Tage" },
  usual: { de: "üblich {range}" },
  contactsOne: {
    de: {
      du: "Ein Kontakt in deinem Adressbuch hat seine Angaben geändert.",
      sie: "Ein Kontakt in Ihrem Adressbuch hat seine Angaben geändert.",
    },
  },
  contactsMany: {
    de: {
      du: "{n} Kontakte in deinem Adressbuch haben ihre Angaben geändert.",
      sie: "{n} Kontakte in Ihrem Adressbuch haben ihre Angaben geändert.",
    },
  },
  contactsLink: { de: "Ansehen, was sich geändert hat" },
  calendarOne: {
    de: {
      du: "Ein Vorschlag für deinen Kalender wartet auf deine Antwort.",
      sie: "Ein Vorschlag für Ihren Kalender wartet auf Ihre Antwort.",
    },
  },
  calendarMany: {
    de: {
      du: "{n} Vorschläge für deinen Kalender warten auf deine Antwort.",
      sie: "{n} Vorschläge für Ihren Kalender warten auf Ihre Antwort.",
    },
  },
  calendarLink: { de: "Zum Kalender" },
  tasksOne: {
    de: {
      du: "Eine vorgeschlagene Aufgabe für deinen Plan wartet auf deine Antwort.",
      sie: "Eine vorgeschlagene Aufgabe für Ihren Plan wartet auf Ihre Antwort.",
    },
  },
  tasksMany: {
    de: {
      du: "{n} vorgeschlagene Aufgaben für deinen Plan warten auf deine Antwort.",
      sie: "{n} vorgeschlagene Aufgaben für Ihren Plan warten auf Ihre Antwort.",
    },
  },
  tasksLink: { de: "Zu meinem Plan" },
  packagesOne: {
    de: {
      du: "Deine Therapeutin oder dein Arzt empfiehlt dir ein Thema.",
      sie: "Ihre Therapeutin oder Ihr Arzt empfiehlt Ihnen ein Thema.",
    },
  },
  packagesLink: { de: "Empfohlenes Thema ansehen" },
  modulesOne: {
    de: {
      du: "Wofür möchtest du {brand} nutzen? Wähle Themen wie „Niedergeschlagenheit“, „Wechseljahre“ oder „Schlaf“; {brand} zeigt dann genau das.",
      sie: "Wofür möchten Sie {brand} nutzen? Wählen Sie Themen wie „Niedergeschlagenheit“, „Wechseljahre“ oder „Schlaf“; {brand} zeigt dann genau das.",
    },
  },
  modulesLink: { de: "Themen wählen" },
  adviceMade: { de: "Stand {when}" },
  adviceRunning: {
    de: { du: "Der Assistent analysiert gerade deine Daten …", sie: "Der Assistent analysiert gerade Ihre Daten …" },
  },
  adviceNow: { de: "Jetzt analysieren" },
  adviceRemove: { de: "Aus dem Kalender entfernen" },
  adviceRemoveAsk: {
    de: { du: "Diese Einträge aus deinem Kalender entfernen?", sie: "Diese Einträge aus Ihrem Kalender entfernen?" },
  },
  adviceRemoveNote: {
    de: {
      du: "Sie werden in deinem Outlook-Kalender gelöscht. Hier lässt sich das nicht rückgängig machen.",
      sie: "Sie werden in Ihrem Outlook-Kalender gelöscht. Hier lässt sich das nicht rückgängig machen.",
    },
  },
  adviceRemoveYes: { de: "Entfernen" },
  illSymptoms: { de: "Beschwerden eintragen" },
  illTemperature: { de: "Temperatur eintragen" },
  illPage: { de: "Verlauf, wieder gesund" },
  adviceRemoved: { de: "Erledigt: aus dem Kalender entfernt ({names})" },
  adviceNotStarted: { de: "Heute geht keine weitere Analyse mehr." },
  adviceOff: {
    de: {
      du: "Schalte die morgendliche Analyse in den Einstellungen des Assistenten ein, dann stehen hier jeden Morgen Empfehlungen für dich.",
      sie: "Schalten Sie die morgendliche Analyse in den Einstellungen des Assistenten ein, dann stehen hier jeden Morgen Empfehlungen für Sie.",
    },
  },
  adviceNoKey: {
    de: {
      du: "Für Empfehlungen braucht der Assistent erst deinen API-Schlüssel.",
      sie: "Für Empfehlungen braucht der Assistent erst Ihren API-Schlüssel.",
    },
  },
  adviceFirst: { de: "Noch keine Empfehlung. Die nächste Analyse kommt morgen früh nach dem Aufstehen." },
  adviceNotAsked: { de: "Für diesen Zeitraum ist die Analyse in den Einstellungen des Assistenten ausgeschaltet." },
  adviceSettings: { de: "Einstellungen" },
});
