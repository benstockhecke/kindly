# ADR-0149: Nachrichten zwischen Person und Fachperson, Benachrichtigungseinstellungen

- Status: Angenommen
- Datum: 2026-12-10
- Ergänzt ADR-0033 (Fachkonten), ADR-0051 (Notizen für die Fachperson), ADR-0048 (Erinnerungen per Mail)
- Geändert durch: [ADR-0153](0153-teilen-nur-mit-fachleuten-angehoerigenkonto.md)

## Kontext

Ben (2026-12-10): „Ich will eine Funktion haben, quasi ein internes Nachrichtensystem, bei dem sich Fachpersonen und Nutzer gegenseitig schreiben können. In dem Zuge ist es wichtig, dass Nutzer und Fachpersonen allgemein Benachrichtigungseinstellungen festlegen können.“

Bisher gab es nur die Notiz der Person für die Fachperson (ADR-0051). Sie ist bewusst eine Einbahnstraße, ohne Antwort.

## Entscheidung

### Wer mit wem

- **Nur entlang einer Freigabe** einer Person an ein **Fachkonto** (Rolle Ärztin, Therapie, Ernährung, Training, Pflege) und **nur solange sie läuft**. Es gibt keine Nachrichten an Fremde und kein Verzeichnis. Die Beziehung, die die Person schon freigegeben hat, ist die Grundlage.
- **Die Person kann das Gespräch je Freigabe ausschalten.** Das Geschriebene bleibt. Endet die Freigabe, liest die Person weiter, die Fachperson nicht mehr.
- **Kein Notfallkanal:** Jede Seite sagt, dass eine Antwort Tage dauern kann, und nennt die Krisennummern.

### Speicherung

- `sharing.Message` (Tabelle `share_message`, Datenbank `data`) gehört der **Person**, unter ihrem Pseudonym. Der Text ist mit ihrem Schlüssel verschlüsselt (`core.notes`), wie ihre Notizen.
- **Zeilenschutz (RLS):**
  - Die Person darf in ihrem Gespräch alles.
  - Die Fachperson darf nur bei aktiver Freigabe: lesen, als „grantee“ schreiben (nicht, wenn die Person Nachrichten ausgeschaltet hat) und „gelesen“ setzen.
- **Unveränderlich:** Ein Trigger verbietet jede Änderung außer „gelesen“. Die Rechte erlauben auf der Spalte nur `read_at`.
- **Missbrauch begrenzen:** höchstens 30 Nachrichten je Stunde, Freigabe und Seite; 4000 Zeichen je Nachricht.
- **Export:** Die Nachrichten stehen im Export der Person (Abschnitt `messages`, Klartext). Die Fachperson hat keinen eigenen Export davon: Die Daten gehören der Person, und nach dem Ende der Freigabe sieht die Fachperson sie nicht mehr. Das ist bei einer Öffnung für Dritte nach Art. 15 zu prüfen.

### Oberfläche

- **Person:**
  - „Nachrichten“ im Menü (auf dem Handy unter „Mehr“), mit der Zahl der ungelesenen;
  - eine Liste der Gespräche je Fachperson;
  - das Gespräch selbst, mit dem Schalter „Nachrichten für diese Freigabe ausschalten“.
- **Fachperson:** „Nachrichten“ in der Hauptnavigation, mit der Zahl der ungelesenen; die Gespräche mit allen, die mit ihr teilen.

### Benachrichtigungseinstellungen (für Personen und Fachkonten)

Eine neue Seite „Benachrichtigungen“ in den Einstellungen.

**Neue Nachrichten per E-Mail:**

| Einstellung | Wirkung |
|---|---|
| sofort | eine Mail, dann keine weitere, bis die Nachrichten gelesen sind; ein reges Gespräch füllt so kein Postfach |
| einmal am Tag, abends | ab 18 Uhr höchstens eine Mail, verschickt vom Housekeeping-Dienst |
| nie | keine Mail |

**Erinnerungen per E-Mail** (nur Personen): ein Hauptschalter über die Einstellung jeder einzelnen Erinnerung (ADR-0048).

**Eine Mail sagt nie, wer geschrieben hat oder was.** Sie sagt nur: „Neue Nachricht in kindly“ mit dem Link zur Anmeldung. Schon der Name einer Therapeutin kann eine Erkrankung verraten, und Mails liegen bei fremden Anbietern.

Die Einstellungen stehen am Konto (Datenbank `default`). Der Webprozess und der Housekeeping-Dienst lesen sie, ohne Gesundheitsdaten zu brauchen.

## Konsequenzen

- Fachperson und Person können sich jetzt schreiben, ohne dass Inhalte das System verlassen.
- Die Notiz für die nächste Sitzung (ADR-0051) bleibt, als Notiz ohne Antwort.
- Offen für später:
  - Anhänge (Dokumente gibt es über die Freigabe schon);
  - Nachrichten an Angehörige (Rolle „friend“): bewusst nicht, solange Ben es nicht will;
  - Push-Benachrichtigungen im Browser.
