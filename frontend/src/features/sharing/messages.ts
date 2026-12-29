// The texts of sharing. The labels of the form's fields, their help and their errors come from the server.
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  sharing: {
    de: { du: "Freigaben", sie: "Teilen" },
  },
  back: {
    de: { du: "← Freigaben", sie: "← Teilen" },
  },
  lead: {
    de: {
      du: "Lass Menschen, die du auswählst, Teile deiner Daten sehen: deine Ärztin Schlaf und Atemtherapie, deinen Trainer das Training. Du entscheidest, was und wie lange, und kannst jede Freigabe jederzeit ändern oder beenden.",
      sie: "Lassen Sie Menschen, die Sie auswählen, Teile Ihrer Daten sehen: Ihre Ärztin Schlaf und Atemtherapie, Ihren Trainer das Training. Sie entscheiden, was und wie lange, und können jede Freigabe jederzeit ändern oder beenden.",
    },
  },
  newShare: { de: "Neue Freigabe" },
  asksFocus: { de: "{name} fragt einen Schwerpunkt an: Werte, die zuerst angezeigt werden sollen, jeweils mit Grund." },
  lookDecide: { de: "Ansehen und entscheiden" },
  activeShares: { de: "Aktive Freigaben" },
  nothingShared: {
    de: { du: "Du teilst gerade nichts.", sie: "Sie teilen gerade nichts." },
  },
  endedOne: { de: "{n} beendete Freigabe" },
  endedMany: { de: "{n} beendete Freigaben" },
  link: { de: "Link" },
  account: { de: "Konto" },
  active: { de: "aktiv" },
  locked: { de: "gesperrt nach falschen Codes" },
  ended: { de: "beendet" },
  ownStatement: { de: "eigene Angabe, nicht geprüft" },
  waitingSignIn: { de: "wartet, bis sich die Person anmeldet" },
  areas: { de: "Bereiche" },
  chosenValues: { de: "ausgewählte Werte" },
  paused: { de: "ruht: Funktion ausgeschaltet" },
  sees: { de: "Sieht" },
  team: { de: "Praxisteam" },
  alsoTeam: { de: "Auch mit dem Team der Praxis teilen: {names}?" },
  shareTeam: { de: "Mit dem Team teilen" },
  until: { de: "Bis" },
  focus: { de: "Schwerpunkt" },
  lastLooked: { de: "Zuletzt angesehen" },
  openRequest: { de: "Offene Anfrage" },
  change: { de: "Ändern" },
  endShare: { de: "Freigabe beenden" },
  endAsk: {
    de: {
      du: "Diese Freigabe beenden? Die Person sieht deine Daten dann nicht mehr.",
      sie: "Diese Freigabe beenden? Die Person sieht Ihre Daten dann nicht mehr.",
    },
  },
  endYes: { de: "Ja, beenden" },
  cancel: { de: "Abbrechen" },
  loading: { de: "Wird geladen …" },
  failed: { de: "Die Seite konnte nicht geladen werden." },
  retry: { de: "Noch einmal versuchen" },
  notDone: { de: "Das hat nicht geklappt. Bitte noch einmal versuchen." },
  // with whom
  withWhom: {
    de: { du: "Mit wem möchtest du teilen?", sie: "Mit wem möchten Sie teilen?" },
  },
  withWhomLead: {
    de: {
      du: "Die Art der Beziehung schlägt vor, was du teilst. Jeden Punkt kannst du auf der nächsten Seite ändern.",
      sie: "Die Art der Beziehung schlägt vor, was Sie teilen. Jeden Punkt können Sie auf der nächsten Seite ändern.",
    },
  },
  professionals: { de: "Fachleute" },
  medical: { de: "Medizin und Therapie" },
  counselling: { de: "Beratung und Begleitung" },
  relatives: { de: "Pflegende Angehörige" },
  relativesNote: {
    de: {
      du: "Für Angehörige, die dich pflegen: Sie bekommen ein eigenes Angehörigenkonto mit eigener E-Mail-Adresse, getrennt von einem Personenkonto, das sie vielleicht haben. Nur dort sehen sie, was du teilst, und wenn du es erlaubst, können sie für dich eintragen.",
      sie: "Für Angehörige, die Sie pflegen: Sie bekommen ein eigenes Angehörigenkonto mit eigener E-Mail-Adresse, getrennt von einem Personenkonto, das sie vielleicht haben. Nur dort sehen sie, was Sie teilen, und wenn Sie es erlauben, können sie für Sie eintragen.",
    },
  },
  close: {
    de: { du: "Menschen, die dir nahestehen", sie: "Menschen, die Ihnen nahestehen" },
  },
  closeNote: {
    de: {
      du: "Nur per Link, für einen Tag oder eine Woche: Menschen aus deinem Umfeld verfolgen deine Daten nicht über lange Zeit, damit niemand vergleicht.",
      sie: "Nur per Link, für einen Tag oder eine Woche: Menschen aus Ihrem Umfeld verfolgen Ihre Daten nicht über lange Zeit, damit niemand vergleicht.",
    },
  },
  // the form of a new share
  otherRelation: { de: "← Andere Beziehung wählen" },
  shareWith: { de: "Teilen mit: {name}" },
  byAccount: {
    de: {
      du: "Die Person bekommt eine E-Mail und sieht deine Daten mit einem eigenen {brand}-Konto, bis du die Freigabe beendest. Passt für Ärztinnen, Therapeuten und Menschen, die dich länger begleiten.",
      sie: "Die Person bekommt eine E-Mail und sieht Ihre Daten mit einem eigenen {brand}-Konto, bis Sie die Freigabe beenden. Passt für Ärztinnen, Therapeuten und Menschen, die Sie länger begleiten.",
    },
  },
  byLink: {
    de: {
      du: "Du bekommst einen Link und einen Zugangscode zum Weitergeben. Ein Konto ist nicht nötig; der Link gilt nur für die gewählte Zeit. Passt für einen einzelnen Termin.",
      sie: "Sie bekommen einen Link und einen Zugangscode zum Weitergeben. Ein Konto ist nicht nötig; der Link gilt nur für die gewählte Zeit. Passt für einen einzelnen Termin.",
    },
  },
  straight: {
    de: {
      du: "Das geht direkt an das {brand}-Konto von {name}. Die E-Mail-Adresse brauchst du nicht; lass das Feld leer.",
      sie: "Das geht direkt an das {brand}-Konto von {name}. Die E-Mail-Adresse brauchen Sie nicht; lassen Sie das Feld leer.",
    },
  },
  oftenChosen: { de: "Oft gewählt für „{role}“: {areas}." },
  tickThese: { de: "Diese anhaken" },
  fineTune: { de: "Feiner einstellen (optional): nur ausgewählte Werte eines Bereichs" },
  fineTuneNote: {
    de: {
      du: "Standardmäßig zeigt eine Freigabe jeden gewählten Bereich vollständig. Hier kannst du einen Bereich stattdessen auf einzelne Werte beschränken. Die Rohdaten eines beschränkten Bereichs werden dann gar nicht geteilt.",
      sie: "Standardmäßig zeigt eine Freigabe jeden gewählten Bereich vollständig. Hier können Sie einen Bereich stattdessen auf einzelne Werte beschränken. Die Rohdaten eines beschränkten Bereichs werden dann gar nicht geteilt.",
    },
  },
  onlyTicked: { de: "{area}: nur die unten angehakten Werte" },
  documents: { de: "Dokumente (nur mit Konto, nie per Link)" },
  documentsNote: {
    de: {
      du: "Ganze Arten schließen auch später hochgeladene Dokumente ein. Einzelne Dokumente kannst du hier jederzeit ergänzen.",
      sie: "Ganze Arten schließen auch später hochgeladene Dokumente ein. Einzelne Dokumente können Sie hier jederzeit ergänzen.",
    },
  },
  mayDo: { de: "Was die Person darf" },
  proxyWarning: {
    de: {
      du: "Eine Vollmacht gibt dieser Person alles, was du selbst siehst, auch dein Tagebuch. Hake sie nur für jemanden an, dem du ganz vertraust.",
      sie: "Eine Vollmacht gibt dieser Person alles, was Sie selbst sehen, auch Ihr Tagebuch. Haken Sie sie nur für jemanden an, dem Sie ganz vertrauen.",
    },
  },
  share: { de: "Freigeben" },
  // the link, shown once
  yourLink: {
    de: { du: "Dein Link", sie: "Ihr Link" },
  },
  linkReady: {
    de: { du: "Dein Link ist fertig", sie: "Ihr Link ist fertig" },
  },
  linkPass: {
    de: {
      du: "Gib Link und Zugangscode auf zwei verschiedenen Wegen weiter, zum Beispiel den Link per E-Mail und den Code am Telefon oder persönlich. Beides wird nur jetzt angezeigt.",
      sie: "Geben Sie Link und Zugangscode auf zwei verschiedenen Wegen weiter, zum Beispiel den Link per E-Mail und den Code am Telefon oder persönlich. Beides wird nur jetzt angezeigt.",
    },
  },
  copyLink: { de: "Link kopieren" },
  copied: { de: "Kopiert" },
  accessCode: { de: "Zugangscode" },
  copyCode: { de: "Code kopieren" },
  worksUntil: {
    de: {
      du: "Gilt bis {date}. Du kannst ihn jederzeit vorher auf der Seite „Freigaben“ beenden.",
      sie: "Gilt bis {date}. Sie können ihn jederzeit vorher auf der Seite „Freigaben“ beenden.",
    },
  },
  done: { de: "Fertig" },
  // changing a share
  changeShare: { de: "Freigabe ändern" },
  changeFor: { de: "Freigabe für {name} ändern" },
  save: { de: "Speichern" },
  agreedFocus: { de: "Vereinbarter Schwerpunkt" },
  agreedFocusNote: {
    de: {
      du: "Die Werte, die du zur vorrangigen Anzeige freigegeben hast, mit den genannten Gründen.",
      sie: "Die Werte, die Sie zur vorrangigen Anzeige freigegeben haben, mit den genannten Gründen.",
    },
  },
  takeBack: { de: "Schwerpunkt zurücknehmen" },
  // a request for a focus
  requestTitle: { de: "Anfrage für einen Schwerpunkt" },
  asks: { de: "{name} fragt einen Schwerpunkt an" },
  asksLead: {
    de: {
      du: "{name} möchte diese Werte zuerst sehen, in dieser Reihenfolge, und schreibt jeweils dazu, warum. Behalte, womit du einverstanden bist. Du kannst es jederzeit zurücknehmen.",
      sie: "{name} möchte diese Werte zuerst sehen, in dieser Reihenfolge, und schreibt jeweils dazu, warum. Behalten Sie, womit Sie einverstanden sind. Sie können es jederzeit zurücknehmen.",
    },
  },
  sharesMore: {
    de: { du: "Damit gibst du mehr frei als bisher.", sie: "Damit geben Sie mehr frei als bisher." },
  },
  opensAreas: {
    de: {
      du: "Die markierten Werte gehören zu Bereichen, die du noch nicht teilst ({areas}). Sie sind nicht angehakt; hake einen nur an, wenn du ihn teilen willst.",
      sie: "Die markierten Werte gehören zu Bereichen, die Sie noch nicht teilen ({areas}). Sie sind nicht angehakt; haken Sie einen nur an, wenn Sie ihn teilen wollen.",
    },
  },
  onlyValueNote: {
    de: {
      du: "„Nur diesen Wert“ ist angehakt: Dann wird nur dieser Wert des Bereichs geteilt, keine Rohdaten. Nimm den Haken nur weg, wenn du den ganzen Bereich teilen willst.",
      sie: "„Nur diesen Wert“ ist angehakt: Dann wird nur dieser Wert des Bereichs geteilt, keine Rohdaten. Nehmen Sie den Haken nur weg, wenn Sie den ganzen Bereich teilen wollen.",
    },
  },
  scrollTable: { de: "Verschiebbare Tabelle" },
  shareQ: { de: "Freigeben?" },
  value: { de: "Wert" },
  reason: { de: "Grund" },
  area: { de: "Bereich" },
  wouldOpen: { de: "würde diesen Bereich öffnen" },
  onlyThis: { de: "nur diesen Wert" },
  addedToChosen: {
    de: { du: "wird zu deinen ausgewählten Werten hinzugefügt", sie: "wird zu Ihren ausgewählten Werten hinzugefügt" },
  },
  approve: { de: "Angehakte Werte freigeben" },
  decline: { de: "Ablehnen" },
  // messages
  messagesTitle: { de: "Nachrichten" },
  messagesBack: { de: "← Nachrichten" },
  messagesLead: {
    de: {
      du: "Schreib mit den Fachpersonen, mit denen du teilst. Ein Gespräch ist möglich, solange die Freigabe läuft; du kannst es auf seiner Seite schließen.",
      sie: "Schreiben Sie mit den Fachpersonen, mit denen Sie teilen. Ein Gespräch ist möglich, solange die Freigabe läuft; Sie können es auf seiner Seite schließen.",
    },
  },
  unread: { de: "ungelesen" },
  noMessages: { de: "Noch keine Nachrichten." },
  endedReadOnly: { de: "Freigabe beendet, nur lesen" },
  messagesOff: { de: "Nachrichten ausgeschaltet" },
  noTalk: {
    de: {
      du: "Noch kein Gespräch. Nachrichten sind mit Fachpersonen möglich, mit denen du",
      sie: "Noch kein Gespräch. Nachrichten sind mit Fachpersonen möglich, mit denen Sie",
    },
  },
  noTalkLink: {
    de: { du: "teilst", sie: "teilen" },
  },
  conversation: { de: "Gespräch" },
  you: {
    de: { du: "Du", sie: "Sie" },
  },
  read: { de: "gelesen" },
  message: { de: "Nachricht" },
  send: { de: "Senden" },
  talkEnded: { de: "Die Freigabe ist beendet: Das Gespräch lässt sich lesen, aber nicht fortsetzen." },
  youSwitchedOff: {
    de: {
      du: "Du hast Nachrichten für diese Freigabe ausgeschaltet.",
      sie: "Sie haben Nachrichten für diese Freigabe ausgeschaltet.",
    },
  },
  allowAgain: { de: "Nachrichten wieder erlauben" },
  switchOff: { de: "Nachrichten für diese Freigabe ausschalten" },
});
