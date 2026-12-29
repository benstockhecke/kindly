# ADR-0114: Garantien in die Datenbank

- Status: Angenommen
- Datum: 2026-12-08
- Auftrag: [auftrag-datenarchitektur-2026-12-08.md](../auftrag-datenarchitektur-2026-12-08.md), AP 3 (DA-05, DA-06, DA-07, DA-08, DA-15, DA-20), Entscheidungen E3, E6, E7

## Kontext

Alle Integritätsprüfungen des Reviews ergaben 0 Treffer, aber nur, weil jeder Codepfad aufpasst:
- **Fachliche Regeln:** Es gab keinen fachlichen CHECK-Constraint.
- **Dieselbe Person:** Außerhalb von `sources` fehlte bei 13 Fremdschlüsseln die Bindung „Zeile und Ziel gehören derselben Person“. Fremdschlüssel-Prüfungen umgehen RLS.
- **RLS-Abdeckung:** Kein Test prüfte sie am Katalog.
- **Zeitgrenzen:** In der Datenbank gab es keine.
- **Löschen eines Kontos:** Es löschte auch den Freigabe-Nachweis der Gegenseite, und Vorschläge eines gelöschten Fachkontos blieben offen (DB-07).

## Entscheidung

1. **RLS-Katalogtest (DA-07):**
   - `tests/test_database_guarantees.py` verlangt für jede Tabelle mit `subject_id` oder `share_id` ENABLE und FORCE sowie mindestens eine Policy.
   - Einzige Ausnahme ist `worker_job` (ADR-0099: nur der Worker, keine Gesundheitsdaten), begründet in `WITHOUT_RLS`.
   - Ein Test schaltet RLS in einem Savepoint ab und zeigt, dass die Prüfung es bemerkt.
2. **Gleiche Person (DA-05, E3):**
   - Je Zieltabelle `UNIQUE (id, subject_id)`, als Index mit `CONCURRENTLY` gebaut. Je Fremdschlüssel ein zusammengesetzter `(<fk>_id, subject_id) → (id, subject_id)`, `NOT VALID` angelegt und danach validiert.
   - Bei `documents_document.contact` und `file_upload.blob` mit `ON DELETE SET NULL (<fk>_id)`.
   - Betroffen sind 13 Schlüssel (der Auftrag nennt 14; gezählt am Katalog von kindly-dev sind es 13), dazu die neuen Exportblöcke.
   - Hilfsfunktionen: `core.isolation.subject_key` und `same_subject`. Die Migrationen enthalten das SQL wörtlich (DA-28).
   - Der Katalogtest meldet künftig jeden Fremdschlüssel zwischen zwei Personentabellen ohne `subject_id`, außer ein zweiter Schlüssel mit `subject_id` deckt dieselbe Spalte ab (Muster `sources`).
3. **CHECK-Constraints (DA-06):** 29 Regeln, je `NOT VALID` und danach `VALIDATE` (Migrationen nicht atomar):
   - **Reihenfolgen:** `start <= end` bei benannten Zeiträumen, Analyse-Läufen, Messwerten, Episoden, Medikamenten, Erinnerungen und Behandlungsplan; `episode_link.first_id < second_id`; Plausibilitätsgrenzen im Katalog.
   - **Bereiche:** Stärke einer Nebenwirkung 0–3, Abrufintervall 15–1440 Minuten, Analysestunde 0–23, Selbstversuch mindestens 1 Tag.
   - **Statuswerte, auf die sich Policies stützen:** `share.kind`, Herkunft und Status von Vorschlägen, Rolle und Status von Assistenten-Nachrichten, Art einer Einnahme, Status von Suche, Aktionen, Aufträgen und Export.
   - Fehlende `choices` sind ergänzt. Eine Link-Freigabe braucht ein Ende (`share_link_ends`).
   - Vorher lieferte C1 auf kindly-dev 0 Treffer.
4. **Zeitgrenzen (DA-08, E7) und JIT (DA-15, E6):**
   - `docker/db/roles.sql`, idempotent:
     - `kindly_web`: `statement_timeout 30s`, `lock_timeout 5s`, `idle_in_transaction_session_timeout 60s`, `jit off`;
     - `kindly_worker`: `5min`, `10min`, `jit off`;
     - `kindly_owner`: `lock_timeout 10s`.
   - Es läuft beim Anlegen des Clusters (`10-app-role.sh`) und bei jedem Deploy (`deploy.sh`, als `postgres` im DB-Container).
   - Dieselben Werte setzt die Anwendung je Prozess in den Verbindungsoptionen (`config/settings.py`, `TIME_LIMITS`). Sie gelten also auch, bevor ein Deploy das Skript gelaufen hat.
5. **Gunicorn-Timeout:** bleibt bewusst bei 900 s, abweichend vom Auftrag (120 s).
   - Grund: Uploads von Quellarchiven bis 4 GB (ADR-0011) laufen im Webprozess und dauern über VPN Minuten. Mit 120 s brächen sie ab.
   - Der Export braucht die lange Zeit nicht mehr (ADR-0113). Hängende Datenbankarbeit beenden jetzt die Zeitgrenzen der Datenbank.
   - Senken, sobald Uploads einen eigenen Weg haben (stückweiser Upload oder eigener Dienst).
6. **Verwaiste Verweise (DA-20, DB-07):**
   - **Freigaben:** `share.grantee` ist jetzt `ON DELETE SET NULL`. Der Trigger `share_grantee_gone` beendet die Freigabe (`revoked_at`) und leert den Adress-Hash, damit niemand sie mit derselben Adresse später übernehmen kann. Die teilende Person behält ihren Nachweis.
   - **Vorschläge:** `planner_entry.suggested_by` und `careplan_task.suggested_by` bekommen einen Fremdschlüssel auf `subject` mit `SET NULL`. Ein offener Vorschlag eines gelöschten Absenders wird per Trigger „abgelehnt“ (`declined`), in derselben Zeile; eine zweite Abfrage käme wegen RLS nicht an die Zeilen.
   - **Kontakte:** `contacts_contact.linked` verliert die Verknüpfung mit dem gelöschten Fachkonto, der Kontakt bleibt.
   - **Generische Verweise:** Medikament und Aufgabe löschen ihre Erinnerung (wie bisher, jetzt mit Test). Ein gelöschter Kontakt verschwindet von der Notfallkarte (Signal in `visit`).
   - D1 und D2 lieferten auf kindly-dev 0 Treffer.
7. **Modell und Migrationen stimmen überein:** Ein Test ruft `makemigrations --check` auf. Die von Hand geschriebenen Migrationen (`SeparateDatabaseAndState`) können so nicht still vom Modell abweichen.

## Abnahme auf kindly-dev (2026-12-08)

- Vor dem Deploy lieferten C1, D1 bis D5 als `postgres` 0 Treffer.
- `SHOW statement_timeout` im Webprozess: `30s`, `jit`: `off`. `SELECT pg_sleep(40)` bricht nach 30,0 s ab.
- Die Rollen tragen die Werte aus `roles.sql` (dev und Staging).

## Alternativen

- **Statuswerte als PostgreSQL-ENUM-Typen:** Ein neuer Wert bräuchte `ALTER TYPE` und ist schwer zurückzunehmen. CHECK lässt sich in einer Migration ersetzen.
- **Zeitgrenzen nur in der Anwendung:** Eine Shell oder psql als `kindly_web` hätte dann keine.
- **Fremdschlüssel `suggested_by` als Django-`ForeignKey`:** Das hätte jede Codestelle geändert, die mit der UUID arbeitet. Der Schlüssel nur in der Datenbank bringt dieselbe Garantie.

## Konsequenzen

- Neue Apps nutzen `core.isolation.forward`, `subject_key` und `same_subject`. Die Katalogtests machen ein Vergessen rot.
- Ein neuer Statuswert braucht eine Migration, die den CHECK ersetzt. So soll es sein: Die Policies lesen die Werte als Literal.
- Lange Arbeit im Webprozess über 30 s bricht ab. Bewusst längere Auswertungen setzen `SET LOCAL statement_timeout`.
- Eine Freigabe an eine Person, die ihr Konto gelöscht hat, steht bei der teilenden Person als beendet in der Liste.

## Regulatorik

- **Zweck und Empfänger:** unverändert.
- **Freigabe-Nachweis:** Er bleibt bei der teilenden Person (Rechenschaft, Art. 5 Abs. 2 DSGVO). Er enthält keine Daten der gelöschten Person außer dem Label, das die teilende Person selbst vergeben hat.
