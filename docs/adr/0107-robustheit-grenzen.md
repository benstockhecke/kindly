# ADR-0107: Grenzen für Anfragen, Dateien, Aufträge und Netz

- Status: Angenommen
- Datum: 2026-12-08
- Ergänzt: [ADR-0099](0099-auftragswarteschlange-worker.md), [ADR-0011](0011-datei-eingang.md), [ADR-0072](0072-betrieb-beta.md)

## Kontext

Der Gesamttest vom 2026-12-07 (AP 5) fand keinen Weg zu fremden Daten, aber viele Wege, kindly mit wenig Aufwand lahmzulegen. Beispiele:

- 200 MB an die Anmeldeseite ohne Konto;
- eine EDF-Datei von 512 Byte, die den Worker stundenlang beschäftigt;
- ein ZIP von 2,4 MB, das 2,1 GB in der Datenbank belegt;
- ein unsinniger `Retry-After` oder ein NUL-Zeichen, die einen Abrufdurchgang oder einen Datentyp dauerhaft blockieren.

Dazu kamen fehlende Speichergrenzen, ein offener Netzausgang von Worker und Assistent und ein kaputtes Zurückrollen.

## Entscheidung

### Anfragen und Dateien

- **Größe einer Anfrage (S-DH1):** Caddy nimmt höchstens 25 MB an, nur der Upload eines Quellen-Archivs darf bis 4,1 GB. Der Webprozess lehnt zu große Anfragen nach `Content-Length` ab, bevor er sie liest (413). `/tmp` von web und worker ist ein tmpfs mit 256 MB.
- **EDF (U-1):** Der Kopf wird gegen die Datei geprüft:
  - keine Datensätze ohne Messwerte;
  - nicht mehr Datensätze, als die Datei enthält, höchstens 100.000;
  - `STR.edf` höchstens 20.000 Tage und nur mit Datumssignal.
- **ZIP (U-2):** Das Verhältnis gepackt zu entpackt wird für jeden Eintrag ab 64 KiB geprüft (bisher erst ab 1 MiB), dazu für das ganze Archiv (höchstens 50-fach ab 256 MB). Je Person höchstens 20 GB Originaldateien.
- **Laborbefund (U-3):** Eine PDF-Seite wird mit höchstens 25 Megapixeln gerendert, A4 weiter mit 200 dpi.
- **Bilder (U-4):** Über 60 Megapixel wird abgelehnt, bevor Pillow dekodiert. Pillow selbst lehnte erst ab 120 ab.

### Aufträge des Workers

- Jede Art von Auftrag hat eine Höchstdauer (Standard 30 Minuten, Uploads 90, Laborbefunde 10). Wird sie überschritten, zählt das als Fehler mit den üblichen Pausen.
- Ein Auftrag, dessen Worker abstürzt, kommt nach der Lease zurück, aber nach fünf Versuchen nicht mehr.
- Läufe, die ein abgestürzter Worker auf „läuft“ hinterlassen hat, werden beim nächsten Abruf derselben Verbindung als „unterbrochen“ geschlossen (IMP-08).

### Importe

- **Retry-After (IMP-01, IMP-05):** Ein Parser für Sekunden und HTTP-Datum, immer endlich, zwischen einer Minute und sechs Stunden.
- **NUL-Zeichen (IMP-02):** werden entfernt, statt den Datentyp dauerhaft zu blockieren.
- **Größe (IMP-03):** Ein Datensatz darf höchstens 1 MB groß sein.
- **Blättern (IMP-06):** Eine Quelle, die dieselbe Position zurückgibt, wird nach der zweiten Seite gestoppt, nicht nach 10.000.
- **„Jetzt abrufen“ (IMP-07):** nicht für Datentypen, deren Abruf gerade läuft, und nicht gegen eine Wartezeit, die die Quelle verlangt hat.
- **Polar (IMP-09):** Eine Seite kann geänderte Zugangsdaten zurückgeben (`Page.credentials`). Polar merkt sich so die erfolgreiche Registrierung und registriert nicht vor jedem Abruf neu.

### Container und Netz

- **Speicher (DB-12):** web 1 GB, worker 1,5 GB, assistant 512 MB.
- **Healthchecks:** web über `/version/`; worker über seinen Herzschlag (`manage.py worker_alive`, still seit 20 Minuten: ungesund).
- **Netzausgang (SEC-SSRF-01/02):** Jede Anfrage ins Internet geht über `core.net.client()`.
  - Der Transport löst den Namen selbst auf und lehnt jede nicht öffentliche Adresse ab. Dann verbindet er genau mit der geprüften Adresse; TLS prüft weiter den Namen. Auch jeder Schritt einer Weiterleitung wird so geprüft.
  - Ein Architekturtest verbietet `httpx.Client(` und `httpx.get(` außerhalb davon.
  - Die SDKs von Anthropic und OpenAI verbinden nur zu ihren festen Adressen.
- **Mailpit auf Staging (S-DH2):** nur von den Adressen in `KINDLY_MAILPIT_FROM` (Voreinstellung: ein Rechner), sonst 404.

### Zurückrollen (DB-15)

- Alle 49 Spalten, die eine Migration nachträglich hinzugefügt hat, haben jetzt einen Standardwert in der Datenbank.
- Neue Spalten brauchen ihn auch; `tests/test_architecture.py` prüft das, `docs/betrieb.md` erklärt es.
- Die Spalte `accounts.user.subject_id` ist ausgenommen, weil sie aus der ersten Woche vor jedem Release stammt.

## Nicht umgesetzt, mit Grund

- **Eigene Datenbankrolle und eigene Schlüssel für den Assistenten (AST-05):**
  - Die neue Rolle müsste in bestehenden Datenbanken der Superuser anlegen. Das geschieht heute nur beim ersten Start.
  - Die API-Schlüssel müssten mit einem neuen Schlüsselpaar neu verschlüsselt werden.
  - Beides betrifft die Produktion, die nur Ben einspielt.
  - Vorschlag für einen eigenen Schritt: eine Rolle `kindly_assistant` mit Rechten nur auf `assistant_*` und lesend auf die Tabellen der Werkzeuge; ein Secret-Unterordner `assistant/` mit eigenem HPKE-Paar; ein Kommando, das die API-Schlüssel umschlüsselt.
  - Bis dahin begrenzt `core.net` den Netzausgang im Code.
- **Netzregel auf dem Host (SEC-SSRF-01, zweiter Teil):** Eine Regel in `DOCKER-USER` oder ein Proxy für das Netz `egress` (nur 443, keine privaten Ziele) gehört auf die Hosts. Das richtet der Betreiber ein.
- **Probe des Zurückrollens in der CI:** Dafür müsste die CI die vorige Version gegen das neue Schema starten. Mit dem Test auf Standardwerte ist die gefundene Ursache abgedeckt.
- **Durchsatz (DB-14):** Drei synchrone gunicorn-Worker reichen für die Beta, rund 21 Anfragen pro Sekunde. Bei mehr Nutzern helfen `--threads` oder mehr Worker. Die teuerste Seite, die Personenansicht im Fachkonto, rechnet bereits mit dem schnelleren Verfahren aus ADR-0100.
- **Export im Worker (DB-05):** Heutige Konten brauchen unter einer Sekunde.
- **Löschungen bei Zeitfenster-Quellen (IMP-04):** Dafür müsste jede Quelle ein „vollständig abgefragtes Fenster“ melden. Das ist ein eigener Umbau der Abrufstrategie, offen in `docs/stand.md`.

## Folgen

- Ein Upload über 25 MB außerhalb der Quellen-Archive scheitert mit 413. Dokumente sind ohnehin auf 20 MB begrenzt.
- Wer 20 GB Originaldateien hat, kann nichts mehr hochladen, bis die Verwaltung hilft.
- Eine Quelle hinter einer privaten Adresse ist nicht erreichbar. Kalender liefen schon vorher über eine eigene Prüfung.
- Speichergrenzen gelten nur, wo Docker sie durchsetzen kann. Auf dev und Staging wird das nach dem Deploy geprüft.
