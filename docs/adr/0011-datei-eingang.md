# ADR-0011: Datei-Eingang: Upload, verschlüsselte Originaldateien, Import im Worker

- Status: Angenommen (2026-12-01, von Claude entschieden, an Ben delegiert; Einspruch jederzeit möglich)
- Datum: 2026-12-01

## Kontext

kindly soll die SD-Karte eines CPAP-Geräts (z. B. ResMed AirSense 11) importieren. Es gibt keine API, die Karte ist die einzige und zugleich reichste Quelle ([quellen/resmed.md](../quellen/resmed.md)). ADR-0007 sieht Dateien als zweiten Eingang vor und verlangt für die Ablage einen eigenen ADR.

Randbedingungen:
- **Größe:** Eine Karte kann über 1 GB in mehreren tausend Dateien haben, als ZIP etwa die Hälfte. Jeder Upload enthält meist alles, auch was schon bekannt ist.
- **Inhalt:** Die Dateien sind Gesundheitsdaten und zugleich **unvertrauenswürdige Eingaben**: Parser-Fehler, Zip-Bomben, Pfadtricks.
- **Bisherige Prinzipien:**
  - Der Webprozess kann gespeicherte Geheimnisse nicht lesen (ADR-0006).
  - Rohdaten bleiben unverändert (ADR-0005, ADR-0007).
  - Nach einer Kontolöschung ist alles weg (Kriterium 8).
  - Getrennte Datenbanken (ADR-0008).

## Entscheidungen

### 1. Upload als ZIP, Import im Worker

- **Was hochgeladen wird:** Der Nutzer lädt ein ZIP der Karte auf einer eigenen Upload-Seite der Quelle hoch.
  - Wie beim Verbinden einer Quelle nur nach frischer Anmeldung.
  - Höchstens 4 GB pro Datei.
- **Wo gelesen wird:** Der **Webprozess liest die Datei nicht**, er speichert sie nur verschlüsselt (Abschnitt 2). Entpacken und Lesen übernimmt der **Worker**. Er hat keinen Zugang zur Konten-Datenbank und kein Netz außer zu den Quellen. Ein Fehler in einem Parser trifft damit den am stärksten eingeschränkten Prozess.
- **Was vorab abgelehnt wird:**
  - mehr als 50 000 Dateien;
  - mehr als 64 MB je Datei;
  - mehr als 16 GB entpackt;
  - Kompression über 1 : 200;
  - Pfade mit `..` oder absolut;
  - verschlüsselte ZIPs.
- **Was nicht zum Format gehört,** wird ignoriert und gezählt.
- **Teile genügen** (Bens Vorschlag, 2026-12-01):
  - Ein Upload darf jede Teilmenge der Karte enthalten, etwa nur neue Tagesordner.
  - Einzelne bekannte Dateien gehen ohne ZIP, etwa die Einstellungen. Die Quelle erkennt sie am Inhalt (`FileSource.single_file`).
  - Jede Datei wird auf ihren festen Pfad auf der Karte abgebildet. Doppelte fallen deshalb immer auf, egal wie gezippt wurde.
  - Eine eigene zweite Upload-Seite für Einstellungen braucht es damit nicht.
- **Für große Karten** gibt es zusätzlich `manage.py upload_archive` (gleicher Weg, siehe `entwicklung.md`).

| Alternative | Warum nicht |
|---|---|
| Ordner im Browser auswählen (`webkitdirectory`) | Tausende Dateien in einer Anfrage, Djangos Grenze liegt bei 100. Auf iPad und Handy geht es nicht. |
| Nur ausgewählte Dateien hochladen | Der Nutzer müsste wissen, was neu ist. Das ZIP der ganzen Karte ist einfacher, und die Doppelten erkennt kindly selbst (Abschnitt 4). |
| Hochladen in Stücken mit JavaScript | Wäre bei großen Karten angenehmer und könnte nach Abbruch fortsetzen. Braucht aber JavaScript im sonst skriptfreien Frontend. Später möglich, ohne das Speichermodell zu ändern. |
| Lesen im Webprozess | Unvertrauenswürdige Dateien im Prozess mit Zugang zu Konten und Sitzungen. Außerdem müsste der Webprozess die Datei entschlüsseln können. |

### 2. Verschlüsselung: Umschlagverfahren, schon beim Empfang

- **Datenschlüssel:** Jede Datei bekommt einen zufälligen 256-bit-Datenschlüssel.
- **Blöcke:** Der Inhalt wird in **Blöcken zu 1 MiB** mit ChaCha20-Poly1305 verschlüsselt.
- **Schutz des Datenschlüssels:** Der Datenschlüssel wird mit **HPKE für den Worker** verschlüsselt, genau wie die Quellenschlüssel (ADR-0006) und an Pseudonym und Datei gebunden.
- **Schutz der Reihenfolge:** Jeder Block trägt als zusätzliche authentifizierte Daten Datei, Position und „letzter Block ja/nein“. Vertauschte, fremde oder abgeschnittene Blöcke fallen auf.
- **Kein Klartext auf der Platte:** Ein eigener Upload-Handler verschlüsselt die Bytes, **während sie ankommen**. Der Klartext liegt nie auf einer Platte, der Speicherbedarf bleibt bei etwa einem Block.
  - Djangos Standard wäre eine temporäre Datei im Klartext.
  - Auch eine abgewiesene Anfrage schreibt nichts: Bis Anmeldung und Reauthentifizierung geprüft sind, verwirft ein zweiter Handler alle Dateibytes. Sonst würde allauth den POST samt Datei zwischenspeichern.
- **Lesen nur im Worker:** Der Webprozess kann die Blöcke schreiben, aber weder lesen (keine Spaltenrechte) noch entschlüsseln (kein privater Schlüssel).
- Keine neue Abhängigkeit, alles aus `cryptography`.

### 3. Ablage in PostgreSQL (`kindly_data`)

| Tabelle | Inhalt |
|---|---|
| `blob` / `blob_chunk` | verschlüsselte Bytes einer Datei, in Blöcken |
| `file_upload` | ein Upload: Status (`receiving` → `uploaded` → `processing` → `done`/`failed`), Zeitzone des Geräts, Zähler, Fehler |
| `raw_file` | eine Originaldatei: Quelle, Gerät (`external_account_id`), Pfad, SHA-256, Größe, erstmals/zuletzt gesehen |

Für alle gelten RLS mit FORCE und Fremdschlüssel mit `DB_CASCADE` am Pseudonym. Das hochgeladene ZIP selbst wird nach dem Import gelöscht, es bleiben die Originaldateien.

| Alternative | Warum nicht (jetzt) |
|---|---|
| Dateisystem (Docker-Volume) | Löschungen (Kriterium 8) laufen dann nicht mit der Datenbank-Kaskade. Es bräuchte einen Aufräumer, der über alle Pseudonyme sieht. RLS greift nicht. Sicherung und Datenbank laufen auseinander. |
| Objektspeicher (S3-kompatibel, z. B. MinIO, AGPL) | Ein weiterer Dienst, und MinIO ist AGPL. Sinnvoll erst bei vielen Nutzern oder Terabytes. Der Speicher steckt hinter `BlobWriter`/`BlobReader` und lässt sich später austauschen. |

**Was wir aufgeben:**
- Die Datenbank wächst um etwa 1 GB je Nutzer und Jahr CPAP-Daten. Sicherungen werden entsprechend größer.
- Für wenige Nutzer ist das unkritisch. Bei einer Kommerzialisierung ist das neu zu bewerten.

### 4. Doppelte erkennen, Änderungen übernehmen

- **Eindeutigkeit:** Eine Originaldatei ist eindeutig über (Pseudonym, Quelle, Gerät, Pfad).
- **Gleicher Inhalt** (SHA-256): Nur „zuletzt gesehen“ wird aktualisiert.
- **Geänderter Inhalt:** Er ersetzt die alte Fassung, etwa `STR.edf`, die jeden Tag wächst. Es gibt keine Versionsgeschichte, wie bei den Rohdatensätzen (ADR-0005).
- **Was von der Karte verschwindet, bleibt in kindly.** Das ist gewollt: Das Gerät rotiert alte Daten vermutlich heraus.
- **Datensätze** gehen wie bei den API-Quellen per Upsert in `raw_record` (gleicher Code).

### 5. Gerät, Zeit, Löschen, Export

- **Gerät:** Die Konto-ID einer Dateiquelle ist die Kennung des Geräts (bei ResMed die Seriennummer, auch in jedem EDF-Kopf). Dateien eines anderen Geräts werden abgelehnt wie ein Konto-Wechsel bei einer API. Nennen die Dateien eines Uploads kein Gerät (nur Einstellungen), gilt das bekannte Gerät der Verbindung. Beim ersten Upload wird so etwas abgelehnt.
- **Mehrere Geräte (Ben, 2026-12-01):** Eine Dateiquelle hat eine **Geräteliste** (`source_device`). Das ersetzt die zuvor umgesetzte einfache „Seriennummer ändern“.
  - **Erstes Gerät:** Der erste Upload trägt sein Gerät automatisch ein.
  - **Weitere Geräte** fügt der Nutzer selbst hinzu, mit Seriennummer oder als freien Eintrag. Den freien Eintrag übernimmt der nächste Upload eines noch nicht eingetragenen Geräts.
  - **Unbekannte Geräte** werden abgelehnt. Das schützt davor, dass versehentlich Daten eines anderen Menschen hineingeraten.
  - **Getrennte Daten:** Die Daten jedes Geräts bleiben über `external_account_id` getrennt.
  - **Entfernen** fragt ohne Voreinstellung, ob die Daten dieses Geräts bleiben oder gelöscht werden. Die anderen Geräte sind nicht betroffen.
  - **Absicherung:** Hinzufügen und Entfernen nur nach frischer Anmeldung.
  - **Dateien ohne Seriennummer** (etwa die Einstellungen allein) gehören zum einzigen Gerät. Bei mehreren Geräten wählt der Nutzer im Upload-Formular.
  - **Bestehende Verbindungen:** Die Migration `sources/0006` hat ihre Seriennummer in die Liste übernommen. `source_connection.external_account_id` bleibt bei Dateiquellen leer.
- **Zeit:** Die Karte kennt nur Ortszeit. Der Nutzer nennt beim Upload die Zeitzone des Geräts. Daraus entstehen `occurred_at` (UTC) und `occurred_tz`. Das ist eine Angabe des Nutzers, also nicht geraten.
- **Löschen:** Ein Upload, der nie fertig wurde, verschwindet nach 6 h. Ein fehlgeschlagener Upload hinterlässt nichts vom Archiv.
- **„Entfernen“ mit „Daten löschen“** und die Kontolöschung entfernen Datensätze **und** Originaldateien.
- **Export:** Die Originaldateien erscheinen im JSON-Export mit Pfad, Größe und Prüfsumme, aber ohne Inhalt. Der Webprozess kann sie nicht lesen. Ein Export der Dateien selbst bräuchte einen Weg über den Worker und ist offen.

### 6. EDF-Leser selbst geschrieben

- **Format:** CPAP-Geräte (und viele Schlaflabore) schreiben EDF/EDF+. Das Format ist klein und genau spezifiziert (edfplus.info).
- **Umsetzung:** Wir lesen es mit der Standardbibliothek (`sources/edf.py`, rund 200 Zeilen).
- **Alternativen:**
  - `pyEDFlib` (BSD) bräuchte NumPy und eine C-Erweiterung.
  - `mne` (BSD) ist viel zu groß.
  - OSCAR (GPL) kommt für Code ohnehin nicht in Frage.

### 7. Gunicorn-Timeout

Ein Upload von 0,6 GB über VPN dauert Minuten. Das Timeout der Web-Worker steigt deshalb von 30 auf 900 s.

**Was wir aufgeben:** Ein Upload belegt einen von drei Web-Workern für seine Dauer. Für wenige Nutzer im LAN/VPN ist das vertretbar. Bei mehr Nutzern kommen Stück-Uploads (Abschnitt 1, Alternativen).

## Konsequenzen

- **Neue Quelle `resmed`** (`src/sources/resmed/`). Weitere Dateiquellen erben von `FileSource` und schreiben nur `import_archive`. Beispiele: Garmin-Export, Laborwerte als CSV, FHIR.
- **Neue Tabellen** mit RLS und Spaltenrechten (Migrationen `sources/0003`, `0004`, `grants_data.sql`).
- **Tests:**
  - Verschlüsselung und Manipulation;
  - Archiv-Grenzen;
  - EDF;
  - ResMed mit einer synthetischen Karte;
  - der ganze Weg Upload → Worker → Datensätze. Dazu gehört, dass dabei keine Datei im Klartext auf der Platte landet.
- **Erste Karte** importiert.
