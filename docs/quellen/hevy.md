# Quellenprüfung: Hevy

Stand: 2026-11-30. Recherche aus öffentlichen Seiten ohne Login. Ergänzt 2026-12-01 um den Strukturtest (Abschnitt 9).
Legende: **[B]** durch Primärquelle bestätigt · **[I]** abgeleitet/unklar · **[S]** nur Sekundärquelle.

## Kurzfazit

- Es gibt eine **offizielle API** mit persönlichem Schlüssel (Hevy Pro). Für den Eigengebrauch ist keine Freigabe nötig. [B]
- Für **Workouts** gibt es einen **Änderungsfeed mit expliziten Löschereignissen** (`/v1/workouts/events?since=…`). Damit lassen sich Workouts sauber inkrementell abrufen. [B]
- Für **Routinen, Ordner, Übungsvorlagen und Körpermaße** gibt es keinen Feed. Dort bleibt nur der periodische Vollabgleich. [B]
- **Webhooks** funktionieren nur mit öffentlicher URL und melden nur neue Workouts. Für ein System nur im Heimnetz kommen sie nicht in Frage. Das stündliche Abrufen per Feed genügt. [B]
- **Kommerzialisierung:** Eine SaaS, bei der andere Nutzer ihre persönlichen Schlüssel eintragen, ist nach den Developer Terms heikel. Vorgesehen ist dafür OAuth mit Review durch Hevy. Ein Ersatz-Tracker ist verboten. [I] Das sollte man vor einer Kommerzialisierung bei Hevy erfragen.

## 1. Zugang

| Punkt | Befund |
|---|---|
| Persönlicher Schlüssel | Erfordert Hevy Pro. Wird im Entwicklerportal developers.hevy.com/api-key erzeugt (Login mit Hevy-Konto). Pro Konto gibt es genau einen Schlüssel. [B] In der Mobile-App gibt es die Seite nicht. [S] |
| Header | `api-key: <KEY>` [B] |
| Rechte | Der Schlüssel „acts as your account“: voller Lese- und Schreibzugriff, keine Scopes. [B] |
| Rotation | Nur widerrufen und neu erzeugen. Der Widerruf wirkt sofort. [B] |
| OAuth 2.0 | Authorization Code. Access Token 1 h gültig, Refresh Tokens rotieren (jeder nur einmal nutzbar). Scopes `read-workout`, `read-routine`, `read-exercise`, `read-body-measurement`, `read-profile` sowie die zugehörigen `modify-*`. Bis 10 Konten ohne Review, danach Review durch Hevy. [B] |

Für uns heißt das: In Baustein 1 nutzen wir den persönlichen Schlüssel. Die Adapter-Schnittstelle sollte OAuth aber schon vorsehen: rotierende Refresh Tokens müssen atomar gespeichert werden.

## 2. Nutzungsbedingungen

Maßgeblich sind die [Developer Terms](https://developers.hevy.com/terms) (Hevy Studios S.L.) [B]:

- Zweck: „interact with their own Hevy data“. Daten eines Nutzers sollen nur ihm selbst zugänglich sein.
- **Verboten** ist unter anderem:
  - Workout-Daten in einen anderen Workout-Tracker importieren.
  - Einen Ersatz-Kraftlogger mit Dauersync bauen.
  - Daten verkaufen.
  - Mit den Daten KI-Modelle trainieren.
  - Zugangsdaten teilen oder Limits umgehen.
- Pflichten:
  - Eine Datenschutzerklärung mit Speicherdauer sowie Weg zum Trennen und Löschen.
  - Angemessene Sicherheit.
  - Sicherheitsvorfälle an Hevy melden.
- Endet der Zugang, müssen die über die Integration erhaltenen Daten gelöscht werden.
- Auftreten nur als „Companion/Add-on“, nicht als Partner; kein Hevy-Logo im eigenen Logo.

Die [allgemeinen AGB](https://www.hevyapp.com/terms-and-conditions/) verbieten in §17 Automatisierung ohne Autorisierung und kommerzielle Nutzung ohne schriftliche Genehmigung, in §16 Reverse Engineering. [B] Die offizielle API mit eigenem Schlüssel gilt als autorisiert. [I]

**Bewertung [I]:**
- Ein persönlicher Import als Archiv und Analysebasis ist gedeckt.
- Grenzfall ist die Klausel „Import into a different workout tracker“. kindly darf deshalb kein Ersatz zum Erfassen von Trainings werden.
- Unsere Pflicht „beim Trennen Daten behalten oder löschen“ passt zur Löschpflicht. Endet der Zugang durch Hevy, müssen wir löschen.
- „Nicht für KI-Training“ ist für spätere Bausteine zu merken. Reine Analyse ist kein Training. Das sollte man trotzdem sauber abgrenzen.

## 3. Fähigkeiten pro Datenart

Paginierung: `page` und `pageSize`, die Antwort enthält `page_count`. Es gibt keine Cursor. [B]

| Datenart | Endpunkte (lesend) | max. pageSize | Änderungsfeed | Löschungen erkennbar | Strategie [I] |
|---|---|---|---|---|---|
| Workouts | `GET /v1/workouts`, `/{id}`, `/count`, `/events?since=` | 10 | **ja** (`updated` mit vollem Workout, `deleted` mit id und `deleted_at`) | **ja, explizit** | Erstimport per Liste, danach Feed mit Überlappung |
| Routinen | `GET /v1/routines`, `/{id}` | 10 | nein (hat `updated_at`) | nur durch Fehlen | Vollabgleich |
| Routinen-Ordner | `GET /v1/routine_folders`, `/{id}` | 10 | nein | nur durch Fehlen | Vollabgleich |
| Übungsvorlagen | `GET /v1/exercise_templates`, `/{id}` | 100 | nein | nur durch Fehlen | Vollabgleich (selten) |
| Übungshistorie | `GET /v1/exercise_history/{templateId}?start_date&end_date` | ohne Paginierung | Zeitfenster | – | abgeleitete Daten aus Workouts, **nicht importieren** |
| Körpermaße | `GET /v1/body_measurements`, `/{date}` | 10 | nein | nur durch Fehlen | Vollabgleich; Schlüssel ist das Datum |
| Profil | `GET /v1/user/info` | – | – | – | bei jedem Lauf: Konto-ID prüfen |

Weitere Hinweise:
- Webhooks [B]:
  - Persönlicher Webhook: `POST {"workoutId"}` bei jedem neu gespeicherten Workout. Nur öffentliche URLs, Antwort innerhalb von 5 s. Nach 3 Fehlversuchen wird der Webhook entfernt.
  - OAuth-Webhook mit HMAC-Signatur.
  - Beide melden **nur neue Workouts**, keine Änderungen oder Löschungen.
- Verhalten von `events?since` bestätigt (Strukturtest 2026-12-01, siehe unten): `since` filtert nach `updated_at`, die Grenze ist **inklusiv**, neue Workouts erscheinen als `updated`. [B]
- Die Pinned Notes stehen im Portal, aber **nicht** in der OpenAPI-Spec. Die API ändert sich also auch undokumentiert. [B]

## 4. IDs und Kontoprüfung

- `GET /v1/user/info` liefert `id` (UUID), `username` und `is_pro`. Mit `id` prüfen wir, ob der Schlüssel noch zum selben Konto gehört. Mit `is_pro` erkennen wir einen auslaufenden Zugang. [B]
- Workouts und Routinen haben UUIDs [B], Ordner numerische IDs [B].
- Übungsvorlagen haben kurze Hex-Strings. Das Schema-Beispiel zeigt dagegen eine UUID; die Angaben sind uneinheitlich. [B]
- Körpermaße haben laut Doku keine ID, der Schlüssel ist das Datum. [B] Tatsächlich liefert die API eine numerische `id` (Abschnitt 9); wir bleiben beim Datum.
- Übungen und Sätze innerhalb eines Workouts haben keine eigene ID, nur einen `index`. [B] Rohdaten speichern wir deshalb **pro Workout als Ganzes**. Ein Update ersetzt das ganze Dokument. Das passt gut zu „Rohdaten unverändert als JSONB“.
- Der Quellenschlüssel für Upserts wäre `(user_id, connection_id, data_type, external_id)`, mit `external_id` = Workout-UUID bzw. Datum bei Körpermaßen. Das ist ein Vorschlag für Schritt 3. [I]

## 5. Zeitzonen

- Zeitstempel sind ISO 8601. Alle Beispiele sind in UTC (`Z`). [B] Tatsächlich haben `start_time`/`end_time` aber einen UTC-Offset (Abschnitt 9).
- **Weder Profil noch Workout enthalten die Zeitzone des Nutzers.** Körpermaße haben ein reines Datum. [B]
- Folge [I]: Die IANA-Zeitzone zum Messzeitpunkt kann der Hevy-Adapter nicht aus der Quelle lesen. Optionen für Schritt 3:
  - Zeitzone aus den Nutzereinstellungen übernehmen, mit Kennzeichnung „angenommen“.
  - Später aus anderen Quellen ableiten, etwa aus Garmin.

## 6. Rate Limits

| Was | Limit | gezählt pro |
|---|---|---|
| alle Anfragen | 1 000 / 5 min | **IP-Adresse** |
| Schreibendes (`POST /v1/workouts` usw.) | eigene Limits | Konto |

- Bei Überschreitung kommt **HTTP 429 ohne `Retry-After`**. Man soll das Fenster abwarten. Das Fenster ist fest und beginnt mit der ersten Anfrage. [B]
- Hevy empfiehlt, geplante Syncs auf eine zufällige Minute zu legen, nicht zur vollen Stunde. [B]
- Für uns: Der Erstimport bei 10 Workouts pro Seite ist unkritisch. Bei 429 bis zu ~5 Minuten warten.
- Später bei vielen Nutzern [I]: Das IP-Limit teilen sich alle Nutzer auf unserem Server. Das ist ein weiteres Argument für OAuth bei Mehrnutzerbetrieb.

## 7. Formate und Versionierung

- Einheiten sind fest metrisch, unabhängig von der Anzeigepräferenz: `weight_kg`, `distance_meters`, `duration_seconds`. [B]
- Bei einigen Körpermaßen (`waist`, `hips` …) steht keine Einheit im Namen, vermutlich cm. [I]
- Pfadversion `/v1/`, Spec-Version 0.0.1. **Es gibt keinen Changelog und keine Deprecation-Regeln.** [B]
- Folge: Rohdaten tolerant gegen Schemaänderungen speichern. Das JSONB-Rohformat ist richtig. Die Adapterversion protokollieren wir in `import_runs`.

## 8. Inoffizielle Wege

- Der CSV-Export aus der App ist offiziell, aber manuell. Er ist ein möglicher späterer Weg für den manuellen Import. [S]
- Inoffizielle Clients der internen App-API (z. B. `hevy-unofficial`) verstoßen gegen AGB §16/§17 und können ohne Vorwarnung brechen. **Nicht nötig, da es eine offizielle API gibt.** [S]

## 9. Strukturtest (2026-12-01)

Der Strukturtest (`sources/hevy/probe.py`) hat nur Feldnamen, Wertarten und Zähler ausgegeben, keine Inhalte. Ergebnisse, alle [B]:

- **Änderungsfeed:** `since` filtert nach `updated_at` und ist inklusiv (`since = updated_at` liefert das Workout, `+1 s` nicht). Neue Workouts erscheinen als `updated`. Die 10 Minuten Überlappung im Adapter sind damit mehr als genug, aber unschädlich (Upsert mit Prüfsumme).
- **Seiten hinter der letzten:** HTTP 200 mit leerer Liste, kein 404. Der Adapter richtet sich nach `page_count` und ist davon nicht betroffen.
- **Keine Rate-Limit-Header** in den Antworten. Der eigene Begrenzer im Adapter bleibt nötig.
- **Zeitstempel:** `created_at`/`updated_at` in UTC mit Sekundenbruchteilen (`…Z`). **`start_time`/`end_time` haben dagegen einen UTC-Offset** (z. B. `+01:00`). Das korrigiert Abschnitt 5: Den Offset zum Trainingszeitpunkt liefert Hevy, die IANA-Zone nicht.
- **Übungsvorlagen:** eingebaute haben Hex-IDs, eigene haben UUIDs.
- **Körpermaße** haben entgegen der Dokumentation eine numerische `id`. Wir bleiben beim Datum als Schlüssel, weil die API Körpermaße über das Datum adressiert (`/{date}`); ein `updated_at` fehlt.
- **Workouts** enthalten `media[]` mit URLs zu Fotos. Die Bilder selbst laden wir nicht.
- Die Workout-Liste ist nach `start_time` absteigend sortiert.
- Der Import selbst lief fehlerfrei für alle fünf Datenarten.

## Offene Punkte zu Hevy

1. ~~Verhalten von `events?since`~~: bestätigt (Abschnitt 9).
2. Zeitzone: Hevy liefert den UTC-Offset zum Trainingszeitpunkt. Ob wir daraus zusammen mit der Zeitzone des Nutzers eine IANA-Zone ableiten (nur wenn der Offset passt), entscheiden wir mit der Aufbereitung der Rohdaten.
3. Vor einer Kommerzialisierung bei Hevy klären, ob kindly als „Companion“ zählt und ob eine OAuth-App mit Review dafür in Frage kommt.

## Quellen

Primär:
- https://developers.hevy.com/ (Overview; `api.hevyapp.com/docs` leitet dorthin weiter)
- https://developers.hevy.com/docs (API-Referenz)
- https://developers.hevy.com/openapi.json (OpenAPI-Spezifikation)
- https://developers.hevy.com/authentication
- https://developers.hevy.com/rate-limits
- https://developers.hevy.com/terms
- https://developers.hevy.com/api-key
- https://www.hevyapp.com/terms-and-conditions/

Sekundär:
- https://www.fitnesssyncer.com/support/hevy
- https://forum.intervals.icu/t/integration-with-hevy/114887?page=3
- https://pypi.org/project/hevy-unofficial/
- https://github.com/chrisdoc/hevy-mcp
