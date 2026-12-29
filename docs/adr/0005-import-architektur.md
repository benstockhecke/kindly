# ADR-0005: Import-Architektur: Worker, Adapter, Synchronisation, Rohdaten

- Status: Angenommen (2026-11-30, von Claude entschieden, an Ben delegiert; Einspruch jederzeit möglich)
- Datum: 2026-11-30

## Kontext

Baustein 1 braucht einen Hintergrundprozess. Er ruft für jeden Nutzer und jede verbundene Quelle regelmäßig Daten ab und speichert sie unverändert.

Aus den Anforderungen und der Quellenprüfung ergeben sich diese Vorgaben:
- **Quellen:** Weitere Quellen müssen ohne Umbau hinzukommen (Abnahmekriterium 5).
- **Strategien:** Die Quellen unterscheiden sich in der Art des Abrufs:
  - Hevy hat einen Änderungsfeed mit Löschereignissen. Seine übrigen Daten brauchen einen Vollabgleich.
  - Garmin liefert nur Zeitfenster mit unterschiedlicher maximaler Länge.
- **Idempotenz:** Ein wiederholter Abruf erzeugt keine Duplikate. Der Fortschritt wird erst nach dem Speichern festgehalten.
- **Abrufweg:** Kein öffentlicher Endpunkt, also nur Abruf, keine Webhooks.
- **Umfang:** Wenige Nutzer, Abruf stündlich. Hevy erlaubt 1 000 Anfragen pro 5 Minuten **pro IP**. Das Limit gilt also für alle Nutzer zusammen.

## Entscheidungen

### 1. Hintergrundprozess: eigener Worker-Prozess, Zeitplan in der Datenbank

Ein eigener Container `worker` startet dasselbe Image mit `python manage.py run_worker`.

- **Zeitplan:** Wann eine Datenart wieder dran ist, steht in `sync_state.next_run_at`.
- **Schleife:** Der Worker prüft etwa alle 30 Sekunden, welche Einträge fällig sind, und arbeitet sie nacheinander ab.
- **Mehrere Worker:** Ein Worker beansprucht einen Sync-Auftrag mit einer **Lease**: Er setzt `next_run_at` atomar 30 Minuten in die Zukunft (`UPDATE … WHERE next_run_at <= now()`). Eine Zeilensperre (`FOR UPDATE`) reicht hier nicht, weil ein Lauf mehrere Transaktionen umfasst; jede Seite wird einzeln gespeichert. Stürzt der Worker ab, wird der Auftrag nach Ablauf der Lease wieder fällig. Neue Verbindungen prüft der Worker in einer einzigen Transaktion mit `SELECT … FOR UPDATE SKIP LOCKED`. Mehrere Worker kämen sich so nicht in die Quere. Vorerst läuft aber nur einer.

| Alternative | Warum nicht |
|---|---|
| Celery + Redis (BSD) | Zwei neue Komponenten (Broker, Beat-Scheduler), viel Konfiguration. Bei stündlichen Abrufen für wenige Nutzer kein Nutzen. Celerys Wiederholungslogik passt nicht zu quellenspezifischen Rate Limits. |
| Django Tasks (eingebaut seit 6.0) | Django bringt nur einen Backend mit, der sofort im selben Prozess ausführt (Immediate), und einen, der nichts tut (Dummy). Einen Backend mit Datenbank-Warteschlange gibt es nur als Zusatzpaket, und einen Zeitplan kennt es gar nicht. Den Zeitplan bräuchten wir trotzdem. |
| cron + Management-Befehl | Keine Überwachung, Überschneidung von Läufen möglich, und der Zeitplan liegt außerhalb der Datenbank. |

**Warum:** Der Zeitplan hängt ohnehin an jedem Eintrag in `sync_state`:
- Jede Datenart hat ihr eigenes Intervall, ihren Backoff nach Fehlern und ihren Erstimport-Fortschritt.
- Eine Warteschlange daneben wäre ein zweiter Ort für denselben Zustand.

Mit Postgres als einzigem Zustandsspeicher entsteht kein zusätzlicher Dienst und keine neue Abhängigkeit.

**Was wir aufgeben:** Eine fertige Überwachungsoberfläche (Flower o. ä.) und automatische Skalierung. Die Statusseite und `import_runs` ersetzen die Überwachung. Sollte später doch eine Warteschlange nötig werden, lässt sie sich hinter der Synchronisationslogik nachrüsten.

### 2. Adapter-Schnittstelle und Fähigkeitenmodell

Jede Quelle ist eine eigene Django-App unter `src/sources/<name>/`. Sie meldet sich beim Start in einer Registry an. Der Adapter beschreibt, was die Quelle kann, und liefert Seiten von Datensätzen. Die Synchronisationslogik entscheidet, **was** abgerufen wird, der Adapter nur, **wie**.

```text
Adapter
  source            "hevy"
  version           "1"                      → landet in import_runs
  credential_kind   api_key | oauth
  data_types        {"workouts": Capabilities(change_feed=True, full_list=True),
                     "sleep":    Capabilities(time_window=MaxWindow(days=30))}
  verify(credentials)            → AccountInfo(external_id=…)   Schlüssel prüfen, Konto-ID
  fetch(credentials, request)    → Iterator[Page(records, cursor, account_id)]
```

**Was die Synchronisationslogik übernimmt** (gemeinsam für alle Quellen):

- **Strategie wählen.** Sie entscheidet nach den gemeldeten Fähigkeiten und nach dieser Rangfolge:
  1. Änderungsfeed
  2. „geändert seit“
  3. Zeitfenster
  4. Vollabgleich
- **Überlappung bei inkrementellen Abrufen:** Sie fragt etwas weiter zurück als nötig, damit nichts durch die Lücke fällt.
- **Erstimport:** in Blöcken rückwärts, standardmäßig 12 Monate, fortsetzbar nach Abbruch.
- **Wiederholung mit wachsender Wartezeit** bei Fehlern.
- **Rate-Limit pro Quelle:** ein gemeinsamer Zähler für alle Nutzer, weil Hevy pro IP begrenzt.
- **Konto-ID prüfen:** Sie gleicht die Konto-ID bei jedem Lauf ab. Weicht sie ab, stoppt sie sofort.

Adapter werfen definierte Fehler:
- `AuthError`: Schlüssel ungültig, die Verbindung braucht Aufmerksamkeit.
- `RateLimited(retry_after)`: später erneut versuchen.
- `TransientError`: kurzfristiges Problem, mit Backoff wiederholen.

Die Synchronisationslogik reagiert darauf einheitlich.

**Alternativen:**
- Eine Basisklasse mit Template-Methoden, die jede Quelle selbst ablaufen lässt. Dann stünde die Strategiewahl in jedem Adapter, und neue Quellen würden Unterschiede in der Logik erzeugen.
- Ein Plugin-System über Entry Points. Für den Eigengebrauch zu viel Aufwand.

**Abnahmekriterium 5** wird so erfüllt: Eine neue Quelle bedeutet eine neue App plus einen Eintrag in `INSTALLED_APPS`. Das ist Konfiguration, kein Umbau. Der Test prüft das mit einer Mock-Quelle, die nur im Test registriert wird.

### 3. Datenmodell der Rohdaten

Alle Tabellen tragen `user_id`. Die Benutzertrennung per Row-Level Security beschreibt [ADR-0006](0006-datentrennung-und-tokenschutz.md).

| Tabelle | Zweck | Wichtige Felder |
|---|---|---|
| `source_connection` | Verbindung eines Nutzers zu einer Quelle | user, source, external_account_id, status (active / needs_attention / disconnected), created_at |
| `source_credential` | verschlüsselter Schlüssel, 1:1 zur Verbindung | connection, key_id, ciphertext (ADR-0006) |
| `sync_state` | Stand pro Verbindung und Datenart | connection, data_type, strategy, cursor (JSONB), complete_until, backfill_until, next_run_at, failures, last_success_at, last_error |
| `import_run` | Protokoll pro Lauf | connection, data_type, started_at, finished_at, status, adapter_version, created/updated/unchanged/deleted, error (ohne Tokens und ohne Inhalte) |
| `raw_record` | ein Datensatz der Quelle, unverändert | user, source, external_account_id, data_type, source_key, payload (JSONB), payload_sha256, source_updated_at, occurred_at (UTC), occurred_tz (IANA), first_seen_at, last_seen_at, missing_in_full_syncs, deleted_at |

- **Eindeutigkeit und Upsert:** Ein Datensatz ist eindeutig über `(user, source, external_account_id, data_type, source_key)`. Gespeichert wird per Upsert (`INSERT … ON CONFLICT DO UPDATE`).
  - Ist der Inhalt unverändert (gleicher Hash), wird nur `last_seen_at` aktualisiert.
  - Der Schlüssel hängt am **Konto bei der Quelle**, nicht an der Verbindung. Wer trennt und dasselbe Konto neu verbindet, bekommt keine Duplikate.
- **Fehlerhafte Antworten** schreiben nichts. Jede Seite wird geprüft (Schlüssel vorhanden, JSON ist ein Objekt) und in einer Transaktion zusammen mit dem Fortschritt (`cursor`) gespeichert. Scheitert die Seite, bleibt der letzte Stand.
- **Löschungen:**
  - Ein ausdrückliches Löschereignis setzt `deleted_at`.
  - Beim Vollabgleich wird `missing_in_full_syncs` hochgezählt. Erst bei 2 wird `deleted_at` gesetzt. Taucht der Eintrag wieder auf, wird der Zähler auf 0 gesetzt.
  - Gelöscht wird nie physisch, solange die Verbindung besteht.
- **Zeit:** Das Feld `occurred_tz` bleibt leer, wenn die Quelle keine Zone liefert (Hevy). Wir raten sie nicht. Das spätere Fachmodell entscheidet, wie es damit umgeht.
- **Kein eigenes PostgreSQL-Schema** für Rohdaten. Django unterstützt Schemas nicht offiziell, Umgehungen wie `db_table = 'raw"."record'` sind brüchig. Die Trennung leisten Tabellennamen, Rechte und RLS. Eine einzige generische Tabelle statt einer Tabelle pro Quelle erlaubt neue Quellen ohne Migration.

**Was wir aufgeben:** Keine Versionsgeschichte der Rohdaten. Ändert sich ein Datensatz an der Quelle, gilt der neue Inhalt. Falls später nötig, kommt eine Tabelle `raw_record_revision` dazu. Die Hashes machen Änderungen schon jetzt erkennbar.

### 4. Oberfläche und API

- **Oberfläche:** serverseitige Django-Templates wie bei der Anmeldung ([ADR-0003](0003-anmeldung.md)).
- **Keine API (Django Ninja) in Baustein 1:** Es gibt keinen Abnehmer, und jeder Endpunkt wäre zusätzliche Angriffsfläche. Sie kommt, wenn eine App oder Analyse sie braucht.

### 5. HTTP-Client für echte Quellen

**httpx** (BSD-3-Clause), von Ben am 2026-11-30 genehmigt. Es bringt Timeouts, Connection-Pooling und einen Mock-Transport für Tests mit.

Mit httpx kommen diese Abhängigkeiten, alle permissiv:
- httpcore (BSD-3)
- h11 (MIT)
- anyio (MIT)
- certifi (MPL-2.0)
- idna (BSD-3)

Die Adapter-Tests laufen gegen nachgebaute, **synthetische** Server nach den Beispielen aus der Dokumentation der Quelle.

## Konsequenzen

- Ein zusätzlicher Container `worker`, gleiches Image, eigene DB-Rolle, eigene Secrets.
- Neue Quellen: App mit Adapter und Tests gegen aufgezeichnete, **synthetische** Antworten.
- Die Statusseite liest nur `sync_state` und `import_run`. Der Worker schreibt.
- Ein einzelner Worker arbeitet alles nacheinander ab. Bei einigen Nutzern und stündlichen Abrufen reicht das bei Weitem.

## Nachtrag 2026-12-01: Garmin ohne Garmins Beispiel-Client

Für Garmin schreiben wir einen eigenen schlanken Client mit httpx (Entscheidung Claude, an Ben delegiert). Garmins Beispiel-Client (`garmin-connect-personal-api-python`, Apache-2.0) nehmen wir nicht:
- Er bräuchte `requests` als zusätzliche Abhängigkeit, neben httpx.
- Er legt Tokens in Dateien ab. Bei uns liegt das Bearer-Token nur im Speicher des Workers.
- Seine Fehler passen nicht zu `AuthError`, `RateLimited` und `TransientError`. Wir müssten ihn ohnehin umhüllen.

Übernommen sind nur die Pfade der Endpunkte, kein Code. **Was wir aufgeben:** Ändert Garmin die API, zieht der Beispiel-Client nicht automatisch für uns nach. Die Strukturprüfung `probe_garmin` und die Tests gegen den synthetischen Server zeigen solche Änderungen an. Details: `docs/quellen/garmin.md`, Abschnitt 10.
