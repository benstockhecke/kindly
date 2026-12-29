// The texts of offline use (ADR-0163).
import { defineMessages } from "../../app/i18n";

export const messages = defineMessages({
  title: { de: "Offline nutzen" },
  lead: {
    de: {
      du: "Ohne Verbindung deine Medikamente abhaken, Werte und Tagebuch eintragen und deine Werte und Analysen ansehen. Auf diesem Gerät liegt dafür eine Kopie, verschlüsselt. Öffnen kannst nur du, mit deinem Passkey: Face ID, Fingerabdruck oder die PIN des Geräts.",
      sie: "Ohne Verbindung Ihre Medikamente abhaken, Werte und Tagebuch eintragen und Ihre Werte und Analysen ansehen. Auf diesem Gerät liegt dafür eine Kopie, verschlüsselt. Öffnen können nur Sie, mit Ihrem Passkey: Face ID, Fingerabdruck oder die PIN des Geräts.",
    },
  },
  whatKept: { de: "Was auf dem Gerät liegt" },
  keptList: {
    de: {
      du: "Die Startseite, Medikamente und Nahrungsergänzung mit dem Plan der nächsten 7 Tage, deine Werte, der letzte Stand der Analysen, das Tagebuch von heute, eigene Werte; dazu Seiten, die du online geöffnet hast. Höchstens 90 Tage alt.",
      sie: "Die Startseite, Medikamente und Nahrungsergänzung mit dem Plan der nächsten 7 Tage, Ihre Werte, der letzte Stand der Analysen, das Tagebuch von heute, eigene Werte; dazu Seiten, die Sie online geöffnet haben. Höchstens 90 Tage alt.",
    },
  },
  rules: {
    de: {
      du: "Ohne Verbindung über 30 Tage lässt sich die Kopie nicht mehr öffnen und wird gelöscht. Beim Abmelden wird sie gelöscht. Nach 5 Minuten im Hintergrund sperrt sich die App wieder. Was du ohne Verbindung einträgst, wird gesendet, sobald du wieder online bist und entsperrst; älter als 14 Tage wird es nicht mehr gesendet.",
      sie: "Ohne Verbindung über 30 Tage lässt sich die Kopie nicht mehr öffnen und wird gelöscht. Beim Abmelden wird sie gelöscht. Nach 5 Minuten im Hintergrund sperrt sich die App wieder. Was Sie ohne Verbindung eintragen, wird gesendet, sobald Sie wieder online sind und entsperren; älter als 14 Tage wird es nicht mehr gesendet.",
    },
  },
  notForYou: { de: "Offline nutzen gibt es nur im eigenen Bereich einer Person." },
  unsupported: {
    de: "Dieser Browser kann keine Passkeys. Offline nutzen geht hier nicht. Am besten klappt es mit Chrome, mit Android und auf dem iPhone ab iOS 18.",
  },
  noPrf: {
    de: {
      du: "Dein Passkey kann hier keinen Schlüssel liefern (die Erweiterung PRF fehlt). Ohne sie bliebe die Kopie unverschlüsselt, deshalb geht Offline nutzen auf diesem Gerät nicht. Am besten klappt es mit Chrome, mit Android und auf dem iPhone ab iOS 18.",
      sie: "Ihr Passkey kann hier keinen Schlüssel liefern (die Erweiterung PRF fehlt). Ohne sie bliebe die Kopie unverschlüsselt, deshalb geht Offline nutzen auf diesem Gerät nicht. Am besten klappt es mit Chrome, mit Android und auf dem iPhone ab iOS 18.",
    },
  },
  cancelled: { de: "Abgebrochen. Es wurde nichts eingerichtet." },
  failed: { de: "Das hat nicht geklappt. Bitte noch einmal versuchen." },
  setUp: { de: "Auf diesem Gerät einrichten" },
  setUpNote: {
    de: {
      du: "Du legst dafür einen Passkey nur für Offline nutzen an. Er meldet dich nicht an und enthält keine Daten.",
      sie: "Sie legen dafür einen Passkey nur für Offline nutzen an. Er meldet Sie nicht an und enthält keine Daten.",
    },
  },
  working: { de: "Einen Moment …" },
  readyHere: { de: "Auf diesem Gerät eingerichtet" },
  since: { de: "Seit {day}" },
  lastSync: { de: "Letzter Abgleich: {when}" },
  pending: { de: "{n} Einträge ohne Verbindung warten" },
  pendingOne: { de: "1 Eintrag ohne Verbindung wartet" },
  syncNow: { de: "Jetzt abgleichen" },
  synced: { de: "Abgeglichen." },
  sendNow: { de: "Entsperren und senden" },
  removeHere: { de: "Auf diesem Gerät entfernen" },
  removeAsk: { de: "Die Kopie auf diesem Gerät löschen? Wartende Einträge gehen dabei verloren." },
  yesRemove: { de: "Ja, löschen" },
  cancel: { de: "Abbrechen" },
  removedHere: { de: "Entfernt. Auf diesem Gerät liegt nichts mehr davon." },
  passkeyStays: {
    de: {
      du: "Den Passkey „{brand} offline“ kannst du in deinem Passwort-Manager löschen; er öffnet nichts mehr.",
      sie: "Den Passkey „{brand} offline“ können Sie in Ihrem Passwort-Manager löschen; er öffnet nichts mehr.",
    },
  },
  devices: { de: "Geräte mit Offline nutzen" },
  thisDevice: { de: "dieses Gerät" },
  deviceLine: { de: "eingerichtet {created}, zuletzt verbunden {seen}" },
  removeDevice: { de: "Entfernen" },
  noDevices: { de: "Noch kein Gerät." },
  // sending what waited
  sent: { de: "{n} gesendet." },
  refused: { de: "{n} nicht übernommen (z. B. ein inzwischen gelöschtes Medikament)." },
  old: { de: "{n} älter als 14 Tage, nicht mehr gesendet." },
  signedOut: { de: "Bitte zuerst anmelden; danach wird gesendet." },
  stillOffline: { de: "Noch keine Verbindung; die Einträge warten weiter." },
  // the offline shell
  noConnection: { de: "Keine Verbindung" },
  nothingLost: {
    de: {
      du: "{brand} erreicht den Server gerade nicht. Deine Daten liegen sicher auf dem Server, nichts geht verloren. Sobald wieder eine Verbindung besteht, lade die Seite neu.",
      sie: "{brand} erreicht den Server gerade nicht. Ihre Daten liegen sicher auf dem Server, nichts geht verloren. Sobald wieder eine Verbindung besteht, laden Sie die Seite neu.",
    },
  },
  notSetUp: {
    de: {
      du: "Wenn du auf diesem Gerät „Offline nutzen“ einrichtest, kannst du hier künftig auch ohne Verbindung eintragen und nachsehen.",
      sie: "Wenn Sie auf diesem Gerät „Offline nutzen“ einrichten, können Sie hier künftig auch ohne Verbindung eintragen und nachsehen.",
    },
  },
  expired: { de: "Die Offline-Kopie war älter als 30 Tage ohne Verbindung und wurde gelöscht." },
  tryAgain: { de: "Noch einmal versuchen" },
  locked: { de: "Gesperrt" },
  unlockLead: {
    de: { du: "Deine Offline-Kopie ist verschlüsselt.", sie: "Ihre Offline-Kopie ist verschlüsselt." },
  },
  unlock: { de: "Entsperren" },
  lock: { de: "Sperren" },
  offlineBar: { de: "Ohne Verbindung · Stand {when}" },
  onlyKept: {
    de: {
      du: "Hier ist, was zuletzt online geladen wurde. Seiten, die nicht dabei sind, kannst du erst wieder online öffnen.",
      sie: "Hier ist, was zuletzt online geladen wurde. Seiten, die nicht dabei sind, können Sie erst wieder online öffnen.",
    },
  },
  backOnline: { de: "Die Verbindung ist wieder da." },
  reload: { de: "Neu laden" },
  crisis: { de: "Hilfe in der Krise, Tag und Nacht:" },
  phone: { de: "Telefonseelsorge" },
  emergency: { de: "Notruf" },
  navToday: { de: "Heute" },
  navMeds: { de: "Medikamente" },
  navValues: { de: "Meine Werte" },
  navAnalyses: { de: "Analysen" },
  navDiary: { de: "Tagebuch" },
  navOwn: { de: "Werte eintragen" },
  navIll: { de: "Akute Beschwerden" },
  navLabel: { de: "Offline verfügbar" },
});
