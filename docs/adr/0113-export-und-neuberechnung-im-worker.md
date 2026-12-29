# ADR-0113: Export und Neuberechnung im Worker, Erinnerungen in der Zeitzone der Person

- Status: Angenommen
- Datum: 2026-12-08
- Auftrag: [auftrag-datenarchitektur-2026-12-08.md](../auftrag-datenarchitektur-2026-12-08.md), AP 2 (DA-01, DA-04, DA-19, KON-08 b), Entscheidungen E1 und E2

## Kontext

- **Export (DA-01, DB-05):** Der Export entstand vollständig im Speicher der Web-Anfrage. Bei 90 MB Rohdaten (etwa 3 Jahre Garmin) beendete der Kernel den Prozess. Art. 20 DSGVO war für Vielnutzer nicht erfüllt.
- **Neuberechnung (DA-04):** `manage.py remap` lief im `migrate`-Container, und `web` startete erst danach. Gemessen wurden 220 Datensätze/s, also etwa 40 Minuten Ausfall bei 50 Garmin-Personen nach einem Mapper-Wechsel. Dazu kam eine Transaktion je Person über Minuten.
- **Erinnerungen (DA-19):** Die Mails warteten im Housekeeping hinter dem Remap und liefen in Serverzeit. Eine Mail ging erst raus und wurde danach markiert. Scheiterte das Markieren, kam sie alle 5 Minuten wieder.

## Entscheidung

- **Export als Auftrag `accounts.export` (E1):**
  1. **Anstoßen:** Die Seite „Daten exportieren“ legt eine `core.ExportFile` an.
     - Der Webprozess schreibt den Kontoteil aus `kindly_accounts` hinein: Konto, Sicherheitsprotokoll, Sitzungen, Beta-Rückmeldungen. Neu: `core.contributions.export_account`.
     - Der Kontoteil ist mit einem zufälligen Dateischlüssel verschlüsselt. Der Schlüssel selbst liegt mit dem Notizschlüssel verschlüsselt in der Zeile, wie bei Dokumenten (ADR-0044).
     - Der Worker hat keinen Zugang zur Konten-DB und bekommt keinen.
  2. **Bauen:** Der Worker schreibt ein ZIP:
     - `account.json`, je Bereich eine JSON-Lines-Datei und `manifest.json` (Format `kindly-export/2`);
     - zeilenweise (`iterator(chunk_size=…)` für Rohdaten, Werte, Episoden und Dokumente);
     - direkt in verschlüsselte Blöcke zu 1 MiB (`core.ExportChunk`, ChaCha20-Poly1305, der letzte Block ist als „final“ gekennzeichnet);
     - ohne temporäre Datei: Das tmpfs des Workers zählt zu seinem Speicher.
  3. **Herunterladen:** Die Seite zeigt „wird erstellt“, dann „Herunterladen“. Der Download wird gestreamt; jeder Block wird im eigenen Personenkontext gelesen.
  4. **Aufräumen:** Nach 7 Tagen löscht der Worker die Datei. Das Housekeeping schickt beim Fertigwerden eine Mail ohne Inhalt, höchstens einmal.
  - Für das Format: `read_archive` setzt das ZIP wieder zu einem Wörterbuch im bisherigen Aufbau zusammen. Die Tests nutzen das.
  - Der Worker darf dafür jede Personentabelle lesen, die auch der Webprozess liest, immer nur in der eigenen Person (RLS `subject_isolation`). Die Freigabe-Policies gelten nur für `kindly_web` und greifen für ihn nicht.
- **Neuberechnung als Auftrag `health.remap` je Person (E2):**
  - `manage.py remap` rechnet nicht mehr, sondern meldet je Pseudonym einen Auftrag an (Priorität 20, zwischen Tagesanalysen und Abruf). `--all` markiert vorher alles; `--now` rechnet wie früher sofort (von Hand).
  - Bewusst abweichend vom Wortlaut des Auftrags ruft `migrate` den Befehl weiter auf. Er meldet nur noch an und dauert Millisekunden je Person. Ohne ihn griffe ein neuer Mapper erst beim nächsten täglichen Housekeeping. Der Webdienst wartet nicht auf die Arbeit.
  - `map_pending` arbeitet in Transaktionen je 200 Datensätze, jeder Satz in einem eigenen Savepoint. Die Suche nach Ausstehendem blättert per Schlüssel (ADR-0112).
  - Das Housekeeping meldet nur noch an und rechnet nicht mehr selbst (KON-15).
- **Zeitzone der Person (DA-19):**
  - Neue Tabelle `profile_settings` in `kindly_data` (Pseudonym, RLS, Export). Sie beginnt mit `time_zone` (IANA, Vorgabe Europe/Berlin), einstellbar unter „Profil und Einstellungen“. AP 5 zieht die übrigen Profilfelder dorthin um (DA-16).
  - Die Middleware aktiviert die Zone je Anfrage: „heute“ und die Uhrzeiten folgen ihr.
  - `send_due` wertet je Person in deren Zone aus. Eine Erinnerung für 08:00 kommt in New York um 08:00 Ortszeit.
- **Höchstens einmal (KON-08 b):** Erinnerungs- und Export-Mails werden vor dem Versand markiert. Scheitert der Versand, fehlt eine Mail, statt alle 5 Minuten wiederzukommen.

## Alternativen

- **Streaming im Request:** Die Anfrage bliebe minutenlang offen und bräuchte den Timeout von 900 s, der in AP 3 sinken soll.
- **Export als Datei im Blob-Speicher (`sources.Blob`):** Blobs sind für den Worker verschlüsselt, der Webprozess kann sie nicht lesen, also auch nicht ausliefern.
- **Remap im Deploy, nur schneller:** Die Ausfallzeit wüchse weiter mit allen Daten aller Personen.
- **Zeitzone am Konto (`kindly_accounts`):** Wohnort und Reisen sagen etwas über eine Person. Sie gehören nach E5 unter das Pseudonym.

## Konsequenzen

- Der Export ist nicht sofort da, sondern nach Sekunden bis Minuten. Er liegt bis zu 7 Tage verschlüsselt in der Daten-DB und in ihren Sicherungen.
- Nach einem Mapper-Wechsel sind die Werte für kurze Zeit gemischt alt und neu, je Datensatz in sich stimmig.
- `export_user_data(user)` gibt es weiter, für Tests und Prüfungen; es baut dasselbe ZIP im Speicher.
- Offen bleibt: `send_due` fragt weiter jede Person mit Konto ab, statt zuerst die Pseudonyme mit Mail-Erinnerungen zu holen (KON-15 (2)). Bei der heutigen Zahl an Konten ist das unkritisch.

## Messung (kindly-dev, 2026-12-08, synthetisches Konto, danach gelöscht)

| Rohdaten | ZIP | Dauer | Spitzenspeicher des Worker-Prozesses |
|---|---|---|---|
| 3.000 Datensätze, 90 MB Payload | 51 MB in 50 Blöcken | 6,8 s | 136 MB (`resource.getrusage`, eigener Prozess) |

Vorher beendete der Kernel den Webprozess bei dieser Menge. Nach dem Deploy startete `web` ohne Wartezeit; `migrate` meldete nur die Neuberechnung an (`queued=6`), der Worker arbeitete sie ab.

## Regulatorik

- **Zweck:** unverändert.
- **Empfänger:** keine neuen. Die Mail sagt nur, dass der Export fertig ist.
- **Verzeichnis:** Die Exportdatei (7 Tage) und `profile_settings` kommen in den Datenarten-Katalog (AP 5.4).
