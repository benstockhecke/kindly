# ADR-0112: Gleichzeitig sicher schreiben

- Status: Angenommen
- Datum: 2026-12-08
- Auftrag: [auftrag-datenarchitektur-2026-12-08.md](../auftrag-datenarchitektur-2026-12-08.md), AP 1 (DA-02, DA-03, DA-22, Teile von DA-10/DA-11)

## Kontext

Zwei Schreibwege ersetzten Daten durch Löschen und Neuanlegen, ohne Sperre und ohne Eindeutigkeit in der Datenbank. Auf der Test-VM des Reviews ergab das:
- zwei gleichzeitige Übersetzungen desselben Rohdatensatzes: in 99 von 100 Fällen doppelte Messwerte (Tagessummen verdoppelt);
- ein Doppelklick auf „genommen“: in 42 von 50 Fällen zwei Antworten (Einnahmetreue falsch, auch in der Freigabe an Fachleute).

Dazu kamen kleinere Lese-Ändern-Schreib-Pfade und doppelte Tagesaufträge der Analyse.

## Entscheidung

- **Übersetzung (DA-02):**
  - `map_pending` sperrt jeden Rohdatensatz mit `SELECT … FOR UPDATE` und prüft danach, ob er noch ansteht (`mapping.stale`). Wer zu spät kommt, wartet und überspringt den Satz.
  - Jede Zeile, die ein Mapper schreibt, bekommt ihre Position im Ergebnis (`ordinal`). Eindeutig je Rohdatensatz: `observation_once` und `episode_once` (Teilindex `WHERE ordinal IS NOT NULL`, angelegt mit `CONCURRENTLY`).
  - Warum eine Position statt des vorgeschlagenen Schlüssels `(raw_record, concept, episode, start)`: Mapper liefern legitim mehrere Werte derselben Größe zum selben Zeitpunkt (Garmin VO2max „allgemein“ und „Rad“ am selben Tag, Tageswerte ohne Uhrzeit). Die Position braucht keine Annahme über die Mapper.
  - Alte Zeilen haben keine Position und werden beim nächsten Übersetzen ersetzt. Auf kindly-dev lieferte D4 vor der Migration 0 Zeilen.
  - Nebenbei: `map_pending` blättert per Schlüssel weiter (`pk > letzter`), statt vor jedem Stapel alles neu zu suchen (ZUG-02).
- **Einnahme (DA-03):**
  - Teil-Unique-Index `meds_event_once (medication, day, slot) WHERE kind IN ('taken','skipped') AND slot <> ''`.
  - `meds.service.record` nutzt `update_or_create`: die jüngste Antwort ersetzt die frühere.
  - Die Migration räumt vorhandene Dubletten auf (die jüngste Antwort gewinnt). Auf kindly-dev: D5 = 0.
- **Lese-Ändern-Schreiben (DA-22):**
  - `careplan.service.tick`: Zeile sperren, dann den Tag ergänzen.
  - `assistant.knowledge.check_all`: Einträge sperren, dann die Marke ergänzen.
  - Entscheidungen über Episoden (`episode_link`): ein `INSERT … ON CONFLICT DO UPDATE` statt „ändern, sonst anlegen“.
- **Tagesaufträge der Analyse:**
  - Teil-Unique-Index `analysis_run_auto_open (subject, recipe) WHERE requested_by='auto' AND status IN ('queued','running')`, dazu `get_or_create` in `schedule.start`.
  - Der Neuaufbau von `feature_value` läuft unter `pg_advisory_xact_lock` je Person. Zwei Worker für dieselbe Person laufen nacheinander, statt am Unique-Index zu scheitern.
- **Regel für die Zukunft:** in `docs/entwicklung.md` („Gleichzeitig schreiben“). Ersetzen nur mit Sperre oder Eindeutigkeit in der Datenbank, und zu jedem neuen Ersetzungspfad ein Paralleltest (`tests/test_concurrency.py`).

## Alternativen

- **Isolationsstufe SERIALIZABLE für diese Pfade:** Der zweite Lauf bricht dann mit einem Serialisierungsfehler ab und müsste wiederholt werden. Die Sperre lässt ihn warten, und danach ist nichts mehr zu tun.
- **Nur die Sperre, ohne Eindeutigkeit:** Ein künftiger Schreibweg ohne Sperre fiele nicht auf. Der Index ist die Rückfallebene.
- **Fachlicher Schlüssel je Messwert:** siehe oben, die Mapper liefern legitim gleiche Schlüssel.

## Konsequenzen

- Jede Übersetzung kostet eine Abfrage mehr (die Sperre). Bei rund 6–8 Anweisungen je Datensatz fällt das nicht ins Gewicht.
- Der Webprozess darf importierte Rohdaten nicht ändern. `FOR UPDATE` findet sie für ihn deshalb nicht, und er überspringt sie, wie bisher schon beim Schreiben.
- `ordinal` ist eine neue Spalte auf den größten Tabellen. Sie ist leer erlaubt, ein Rücksprung auf eine ältere Version funktioniert also weiter.

## Regulatorik

- Keine Änderung an Zweck, Empfängern oder Datenarten.
- Die Korrektur verhindert falsche Tagessummen und eine falsche Einnahmetreue. Das ist eine Verbesserung der Datenqualität, keine neue Funktion.
