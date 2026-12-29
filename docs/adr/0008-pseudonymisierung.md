# ADR-0008: Pseudonymisierung und Trennung der Identitätsdaten

- Status: Angenommen (2026-12-01; Ben: Stufenplan; Stufe-1-Variante von Claude entschieden, Einspruch jederzeit möglich)
- Datum: 2026-12-01

## Kontext

Bisher liegen Konten (E-Mail, Passwort-Hash, MFA, Sitzungen mit IP-Adressen) und Gesundheitsdaten in **einer** Datenbank. Jede Zeile mit Gesundheitsdaten verweist über `user_id` direkt auf das Konto.

Bens Wunsch (2026-12-01): Die Daten, mit denen sich die Pseudonymisierung rückgängig machen lässt, sollen in eine eigene Datenbank auf einem eigenen Server. Das entspricht der DSGVO: Bei Pseudonymisierung sind die Zusatzinformationen getrennt aufzubewahren (Art. 4 Nr. 5, Art. 25, Art. 32).

Bewertung (im Gespräch vorgelegt):

| | |
|---|---|
| **Schützt gegen** | <ul><li>Diebstahl der Gesundheitsdatenbank oder ihrer Sicherung</li><li>Fehler (etwa SQL-Injection), die nur eine Datenbank erreichen</li><li>Personen, die nur einen der beiden Server verwalten</li></ul> |
| **Schützt nicht gegen** | <ul><li>Übernahme der Web-Anwendung, denn sie braucht beide Teile</li><li>Inhalte, die die Person selbst verraten: Befunde mit Namen, Tagebücher, GPS-Spuren ab der Haustür, Konto-IDs bei Quellen</li><li>gemeinsame Sicherungen beider Server</li></ul> |
| **Kostet** | <ul><li>Fremdschlüssel und kaskadierendes Löschen über Datenbanken hinweg sind nicht möglich, Kontolöschung und Export laufen deshalb über zwei Datenbanken</li><li>mehr Betrieb (ab Stufe 3)</li></ul> |

## Entscheidung

Umsetzung in drei Stufen (Ben, 2026-12-01).

### Stufe 1, jetzt: Pseudonym und zwei Datenbanken

- **Zwei Datenbanken** auf demselben PostgreSQL-Server:
  - `kindly_accounts`: Konten, E-Mail-Adressen, MFA, Sitzungen, Admin und Cache. Alles, was eine Person identifiziert.
  - `kindly_data`: Quellen, Zugangsdaten (verschlüsselt), Sync-Status und Rohdaten, später das gemeinsame Modell (ADR-0007).
  - In Django heißen sie `default` und `data`. Ein Datenbank-Router legt fest, welche App wohin gehört. **Fremdschlüssel zwischen den beiden gibt es nicht.**
- **Pseudonym:**
  - Jedes Konto bekommt eine zufällige `subject_id` (UUID v4). Sie ist nicht aus der Nutzer-ID oder der E-Mail abgeleitet und deshalb nicht zurückrechenbar.
  - In `kindly_data` gibt es nur diese ID: Die Tabelle `subject` enthält eine Zeile je Pseudonym, alle Gesundheitstabellen verweisen darauf (`DB_CASCADE`).
  - Die Zuordnung Konto → Pseudonym steht **nur** in `kindly_accounts`.
- **Row-Level Security** prüft künftig `subject_id = kindly_current_subject_id()`. Die Datenbankeinstellung heißt dann `kindly.subject_id`. Sonst bleibt alles wie in ADR-0006.
- **Rollen:**

  | Rolle | `kindly_accounts` | `kindly_data` |
  |---|---|---|
  | `kindly_web` | ja | ja |
  | `kindly_worker` | **kein Zugang** | ja |
  | `kindly_owner` | ja | ja |

  Der Worker kann damit nicht einmal mehr technisch feststellen, wem die Daten gehören. Er bekommt im Prozess nur die Verbindung zu `kindly_data`, die Standardverbindung ist für ihn eine Attrappe, die jeden Zugriff ablehnt.
- **Kontolöschung in drei Schritten,** jeder Schritt wiederholbar:
  1. In `kindly_accounts` den Löschwunsch vermerken, das Konto sperren und alle Sitzungen beenden.
  2. In `kindly_data` das Pseudonym löschen. Die Datenbank löscht alle Daten kaskadierend mit.
  3. Das Konto in `kindly_accounts` löschen.

  Bricht der Ablauf nach Schritt 1 ab, ist das Konto gesperrt und unbenutzbar. Der Befehl `manage.py complete_account_deletions` beendet die Löschung später. Er wird auch bei jedem Start des Dienstes `migrate` ausgeführt.
- **Export:** Die Kontoteile kommen aus `kindly_accounts`, die Daten aus `kindly_data` unter dem Pseudonym. Das Pseudonym selbst steht nicht im Export.

### Stufe 2, mit den jeweiligen Quellen: identifizierende Inhalte schützen

- **Laborbefunde:** Es werden **nur die Werte** erfasst, keine eingescannten Befunde (Ben). Name, Geburtsdatum und Versichertennummer aus dem Befundkopf kommen damit gar nicht erst ins System.
- **Fließtext** wird zusätzlich verschlüsselt (Ben, ADR-0007). Ein eigener ADR klärt das Wie.
- **GPS-Spuren** (z. B. von Läufen) werden verschlüsselt oder um den Start- und Zielbereich gekürzt. Das entscheiden wir, wenn die erste Quelle mit GPS kommt.
- **Konto-IDs bei Quellen** (`external_account_id`) sind ein Weg zurück zur Person, denn der Anbieter kennt sie. Kandidat: nur noch einen Schlüssel-Hash (HMAC mit einem Geheimnis des Workers) speichern. Der Worker kann damit weiter vergleichen, ob ein Schlüssel noch zum selben Konto gehört.

### Stufe 3, mit der Produktions-VM: getrennte Server

- `kindly_accounts` zieht auf einen eigenen Datenbankserver, **mit getrennter Sicherung**. Werden beide gemeinsam gesichert, sind sie in der Sicherung wieder vereint.
- Dank Stufe 1 ist das eine Konfigurationsänderung (Host und Zugangsdaten der Verbindung `default`), kein Umbau.

## Alternativen

| Alternative | Warum nicht (jetzt) |
|---|---|
| **Sofort ein zweiter Datenbank-Container** auf kindly-dev | Bringt auf demselben Host mit derselben Sicherung kaum mehr Schutz als zwei Datenbanken mit getrennten Rollen. Kostet Speicher und Einrichtung. Weil Django die beiden schon als getrennte Verbindungen führt, ist der spätere Umzug (Stufe 3) gleich einfach. |
| **Zwei Schemas in einer Datenbank** | Schwächer: Wer sich mit der Datenbank verbinden darf, kommt an beide Schemas, sobald ein Recht falsch gesetzt ist. Der Worker ließe sich nicht über das Verbindungsrecht aussperren, und Fremdschlüssel über Schemas hinweg wären möglich und verlockend. |
| **Pseudonym als Hash der Nutzer-ID oder E-Mail** | Rückrechenbar: Man probiert alle Nutzer-IDs oder bekannte E-Mail-Adressen durch. Ein zufälliges Pseudonym ist es nicht. |
| **Nur Pseudonym, eine Datenbank** | Billiger. Aber jeder Zugriff auf die Datenbank, jede Sicherung und auch der Worker sähe die Zuordnung. Genau die soll getrennt werden. |
| **Gleich alles auf getrennte Server** | Richtig für die Produktion (Stufe 3). Auf der Lab-VM ohne getrennte Sicherung bringt es keinen echten Gewinn. |

## Konsequenzen

- **Neuaufbau:** Die Datenbank auf kindly-dev wird neu aufgesetzt, weil das Init-Skript die zweite Datenbank anlegen muss. Alle Konten und Daten dort gehen dabei verloren. Es gibt nur Testdaten, und den Hevy-Testnutzer legen wir neu an.
- **Atomare Abläufe** in den Quellen müssen die Verbindung `data` nennen (`transaction.atomic(using="data")`). Ein `atomic()` ohne Angabe würde sonst still nur die Konten-Datenbank absichern. Ein Test prüft, dass der Code kein `atomic()` ohne Datenbankangabe enthält.
- **Tests** greifen auf beide Datenbanken zu (`django_db(databases="__all__")`) und laufen weiter als echte Rollen.
- **Abfragen, die Konto und Gesundheitsdaten verbinden,** etwa „Nutzer mit den meisten Workouts“, sind per SQL nicht mehr möglich. Das ist gewollt.
- **Die Admin-Oberfläche** zeigt nur Konten. Gesundheitsdaten sieht der Admin weiterhin nicht (RLS).
- **Ersetzt teilweise ADR-0006:** RLS über `subject_id` statt `user_id`, Worker ohne Zugang zur Konten-Datenbank. Rollen, HPKE und Netze bleiben.
