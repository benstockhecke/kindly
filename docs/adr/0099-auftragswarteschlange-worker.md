# ADR-0099: Auftragstabelle für den Worker

- Status: Angenommen
- Datum: 2026-12-07

## Kontext

Der Worker (`run_worker`) fragte in einer einzigen Schleife nacheinander acht Arten von Arbeit ab:

- Verbindungen prüfen, fällige Abrufe, Uploads,
- tägliche Analysen, Analyseaufträge, Laborbefunde,
- Aktionen bei Quellen, Packungsfotos.

Daraus ergaben sich drei Probleme:

- Ein langer Abruf hielt alles andere auf, auch ein Packungsfoto, auf das jemand auf der Seite wartet.
- Jede neue Art von Arbeit brauchte eine weitere `process_*`-Funktion in dieser Schleife. Der Worker im Kern von `sources` importierte dafür `analysis`, `documents`, `meds` und `accounts` (ADR-0098).
- Zwei Worker nebeneinander waren nicht vorgesehen.

## Entscheidung

**Eine Auftragstabelle** `worker_job` in der Daten-Datenbank (`core.models.Job`):

- Spalten: Art, Bezug (die Id des Elements in der Tabelle der App), Pseudonym, Priorität, Fälligkeit, Status, Versuche, letzter Fehler (nur die Art des Fehlers).
- Keine Gesundheitsdaten.
- Nur der Worker hat Rechte darauf. Der Webprozess sieht sie nicht.
- Jedes Element steht höchstens einmal darin (eindeutig nach Art und Bezug).
- Kein Redis und kein Celery, also keine neue Abhängigkeit.

**Arten melden sich an** (`core/jobs.py`, in `AppConfig.ready()`). Jede Art bringt zwei Funktionen mit:

- `find()` nennt die fälligen Elemente aus den eigenen Tabellen der App. Diese Tabellen bleiben die Wahrheit: Ein Upload ist „hochgeladen“, ein Abruf „fällig“. Die Auftragstabelle sagt nur, wer was als Nächstes tut. Deshalb musste kein Erzeuger geändert werden, und der Webprozess braucht keine Rechte auf die Tabelle.
- `handle(bezug, pseudonym)` erledigt ein Element.

| Art | App | Priorität |
|---|---|---|
| `sources.verify`, `sources.action`, `meds.photo`, `meds.lookup` | Quellen, Medikamente | 100: jemand wartet auf der Seite |
| `sources.upload`, `documents.labread`, `analysis.run` | Quellen, Dokumente, Analyse | 60: angestoßen, aber niemand wartet auf der Seite |
| `analysis.daily` | Analyse | 30 |
| `sources.sync` | Quellen | 10: regelmäßiger Abruf |

**Ablauf** (`jobs.work`, aufgerufen von `core/management/commands/run_worker.py`):

1. Planen: Jede Art nennt ihre fälligen Elemente, neue werden eingetragen.
2. Den nächsten fälligen Auftrag mit der höchsten Priorität nehmen: `SELECT … FOR UPDATE SKIP LOCKED`, Status „läuft“.
3. Erledigen, danach den Auftrag löschen.
4. Wieder planen. So rückt neue kurze Arbeit vor die nächsten langen Abrufe.

**Fehler und Wiederholung:**

- Ein Fehler im Handler führt zu einem neuen Versuch nach 2, 4, 8 … Minuten.
- Nach fünf Versuchen bleibt der Auftrag einen Tag lang „fehlgeschlagen“. Das Element wird so lange nicht neu geplant, danach darf es wieder.
- `raise Later()` heißt „in einer Minute noch einmal“, zum Beispiel für eine Verbindung, die nach einem vorübergehenden Fehler noch geprüft wird.
- Ein Auftrag, dessen Worker abgestürzt ist, wird nach zwei Stunden wieder frei.

**Mehrere Worker:**

- Dank `SKIP LOCKED` nimmt jeden Auftrag nur einer. Ein Test lässt zwei Worker nebeneinander 40 Aufträge abarbeiten.
- Die Funktionen der Apps behalten ihre eigenen Sperren (etwa die Lease von `run_sync`) als zweite Sicherung.

**Dienste neben den Aufträgen:**

- Die Prüfung gegen Pwned Passwords muss in Sekunden antworten, während jemand ein Passwort wählt. Ein Auftrag könnte hinter einem langen Abruf warten, auch mit hoher Priorität.
- Sie bleibt deshalb ein eigener Thread. `accounts` meldet ihn als Dienst an (`jobs.services`).

**Housekeeping bleibt ein eigener Container.** Es braucht die Konten-Datenbank:

- Sitzungen, Sicherheitsprotokoll und Änderungshistorie aufräumen,
- unterbrochene Kontolöschungen abschließen,
- Erinnerungen per E-Mail verschicken, wofür es die Adressen braucht.

Der Worker hat bewusst keinen Zugriff auf die Konten-Datenbank (ADR-0008, ADR-0004). Ihm diesen Zugriff zu geben, um rund 75 MB Speicher zu sparen, wäre der falsche Tausch.

## Konsequenzen

- Eine neue Art von Arbeit ist eine Anmeldung in der eigenen App. `run_worker` und `core` bleiben unverändert.
- Ein Packungsfoto wartet nicht mehr hinter einem Abruf, sondern nur noch hinter dem Auftrag, der gerade läuft.
- Ein zweiter Worker ist möglich (`docker compose up --scale worker=2`). Sinnvoll ist er erst, wenn lange Abrufe die kurzen Aufträge spürbar verzögern.
- Das Planen kostet pro Durchgang eine Abfrage je Art, das sind derzeit neun kleine Abfragen.
- Die alten `process_*`-Funktionen bleiben als Hilfen für Tests und Kommandos. Der Worker benutzt sie nicht mehr.
