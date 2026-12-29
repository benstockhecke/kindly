# Quellenprüfung: Garmin

Was Garmin unter den einzelnen Werten versteht (Stress, Schlafwert, Ruhepuls, HRV …): [garmin-begriffe.md](garmin-begriffe.md).

Stand: 2026-11-30. Recherche aus öffentlichen Seiten ohne Login. Ergänzt 2026-12-01 um den Strukturtest (Abschnitt 9) und den Adapter (Abschnitt 10).
Legende: **[P]** Primärquelle (Garmin) · **[S]** Sekundärquelle · **[U]** unklar/nicht belegt · **[I]** eigene Ableitung.

## Kurzfazit

- **Die „Personal API“ gibt es.** Sie heißt **Garmin Connect Personal API**, gestartet um den 21.10.2026. [P]
  - Den Schlüssel erzeugst du selbst in Garmin Connect Web; Antrag und Freigabe entfallen.
  - Zugriff nur lesend und nur per Abruf (Pull). [P]
  - **Für eine App, die nur im LAN/VPN läuft, ist das genau passend:** Es braucht keinen öffentlichen Webhook-Endpunkt.
- Sie ist **nur für die eigenen Daten** gedacht: „not intended for commercial applications serving multiple end users“. [P]
  - Für eine spätere SaaS-Version braucht es die Business-Stufen Starter oder Enterprise.
  - Beide arbeiten mit Push oder Ping (Garmin schickt Daten oder eine Benachrichtigung aktiv an den Server) und brauchen deshalb einen öffentlichen HTTPS-Endpunkt.
  - Dazu kommen eine Prüfung durch Garmin und strengere Regeln zur Datenweitergabe. [P]/[S]
- Es gibt **keinen Änderungsfeed** und **keine Löschereignisse**. Strategie: Zeitfenster abfragen und ein gleitendes Fenster der letzten Tage immer wieder neu holen. [P]/[I]
- Datenumfang:
  - **Enthalten:** Aktivitäten (inkl. FIT-Originaldatei), Tageswerte, Schlaf, HRV, Puls, Body Battery, SpO2, Gewicht und Körperzusammensetzung, VO2max, Zyklus. [P]
  - **Fehlt:** Training Readiness, Training Status, Recovery Time und einige Intraday-Reihen. [P]
- **Intraday-Daten** (Werte über den Tag verteilt) reichen offenbar nur wenige Monate zurück. **Sie sollten früh und laufend gesichert werden.** [S]
- Inoffizielle Bibliotheken:
  - **garth** ist eingestellt.
  - **python-garminconnect** (MIT) wird gepflegt, läuft aber über interne App-Schnittstellen mit Benutzername und Passwort. Garmin blockiert diesen Weg aktiv. [P]/[S]
  - Höchstens als Ergänzung für fehlende Werte, mit deutlichem Risiko.

## 1. Offizielle Optionen

### A) Personal API (für uns relevant)

| Punkt | Befund |
|---|---|
| Zielgruppe | „Secure access to your own Garmin Connect data for individuals“, also Entwickler, Hobbyisten, Datenfans. [P] |
| Schlüssel erzeugen | Unter https://connect.garmin.com/app/settings/personalApiToken. Dabei akzeptierst du Zusatzbedingungen und wählst eine Laufzeit von 30, 90 oder 180 Tagen oder 1 Jahr. Der Schlüssel wird nur einmal angezeigt. Etwa eine Woche vor Ablauf kommt eine Erinnerungs-E-Mail. Du kannst ihn jederzeit löschen, dann werden alle Tokens ungültig. [P] |
| Token | `POST https://personal.connectapi.garmin.com/personalapitoken-service/personal-api/personal-api-key/token` mit Header `Authorization: ApiKey <key>`. Zurück kommt ein Bearer-Token (JWT), gültig 24 h oder bis zum Schlüsselablauf. Es gibt keinen Refresh-Token; man fordert einfach einen neuen an. [P] |
| Server | `https://personal.connectapi.garmin.com` [P] |
| Kosten | Nicht genannt [U]; laut DC Rainmaker kostenlos [S]. |
| Beispiel-Client | `github.com/garmin/connect-personal-api-python`, Apache-2.0, Python ≥ 3.12 (PyPI: `garmin-connect-personal-api-python`). [P] |

**Bedingungen:**
- Öffentlich [P]: nicht für kommerzielle Anwendungen mit mehreren Endnutzern.
- Die Zusatzbedingungen sieht man nur in Garmin Connect. Laut Wiedergabe in einem GitHub-Issue [S] gilt:
  - Der Schlüssel ist persönlich und nur für Werkzeuge „for your own use“ bestimmt.
  - Weitergabe und Verkauf sind verboten.
  - Garmin darf ohne Vorwarnung drosseln oder sperren.
- **Bitte beim Erzeugen des Schlüssels selbst lesen.** Das ist der einzige Weg, die Bedingungen aus erster Hand zu sehen.

### B) Business-Stufen Starter und Enterprise (nur für spätere Kommerzialisierung)

| | Starter | Enterprise |
|---|---|---|
| APIs | Activity, Health, Women's Health, Training, Courses [P] | wie Starter + Golf [P] |
| Lieferung | nur Push [P] | Push oder Ping/Pull [P] |
| Historie | keine [P] | „1 month +“ [P], Backfill braucht eine Nutzererlaubnis [S] |
| Nutzer | begrenzt [P], laut DC Rainmaker bis 1 000 [S] | unbegrenzt [P] |
| Kosten | kostenlos [S] | ca. 1 000 USD Einstieg plus Gebühr pro aktivem Nutzer, ab spätestens 1.4.2027 [S] |
| Auth | OAuth 2.0 mit PKCE [P] | ebenso |

Weitere Punkte zu den Business-Stufen:
- **Öffentlicher HTTPS-Endpunkt nötig.** Mit LAN/VPN-only geht das nicht ohne öffentliches Relay. [S]/[I]
- Im Agreement (China-Fassung, die globale kann abweichen [U]):
  - Nutzung „solely for internal business purposes“.
  - Keine Einnahmen ohne Zustimmung von Garmin.
  - Bei KI-Nutzung ist eine Transparenzerklärung Pflicht.
  - Sicherheitsvorfälle müssen innerhalb von 24 h gemeldet werden. [P]
- Neu im Oktober 2026: Lizenznehmer dürfen Garmin-Daten nicht ohne Zustimmung an nicht freigegebene Dienste weitergeben. [S]

## 2. Datenlieferung der Personal API

- Nur GET, also nur lesen. Es gibt weder Webhooks noch eine Abfrage „geändert seit“. [P]
- Abgefragt werden Zeitfenster. Die maximale Länge hängt vom Endpunkt ab [P]:

| Endpunkt | max. Fenster |
|---|---|
| Tageswerte (`dailysummaries`) | 1 Jahr |
| Gewicht | 364 Tage |
| Schlaf, Hydration, Body Battery | 31 Tage |
| Schritte, Stress | 28 Tage |

- Aktivitäten:
  - Abruf mit Offset und Limit (Standard 99), gefiltert über `startDate`/`endDate` als lokales Datum. [P]
- Änderungen und Löschungen:
  - Es gibt kein Signal dafür. Teilweise existiert das Feld `lastUpdateDate`. [P]
  - **Strategie [I]:** Das Fenster der letzten ~7–14 Tage bei jedem Lauf neu holen und per Upsert speichern. Löschungen erkennt man nur durch Fehlen in zwei vollständigen Abgleichen. Das entspricht unserer Anforderung.
- Historie:
  - Garmin dokumentiert keine Vorhaltedauer. [U]
  - Laut einem Einzeltest [S] reichen Tageswerte und Schlaf bis 2018 zurück.
  - Intraday-Reihen (Puls, 5-min-HRV, Body Battery) reichten im selben Test aber nur bis 2026-07-01. **Das ist ein Argument, den Garmin-Adapter nicht zu spät zu bauen.**
- Widerruf: Ein abgelaufener oder gelöschter Schlüssel liefert 401. Ein eigenes Abmeldeereignis gibt es nicht. [P]

## 3. Datenarten der Personal API

26 GET-Endpunkte laut OpenAPI-Spec [P], gruppiert:

| Gruppe | Beispiele |
|---|---|
| Aktivitäten | Suche/Liste, Detail inkl. Splits, Workouts, Aktivitätstypen, **Originaldatei (FIT als ZIP)** |
| Tageswerte | `dailysummaries` (Bewegung, Kalorien, Puls, Intensitätsminuten, Stress, Body Battery, Hydration, Atmung, SpO2), Schritte-, Stress- und Hydrationsstatistik |
| Schlaf | Phasen, Score, SpO2, Atmung, Nickerchen, Schlafbedarf, Atemaussetzer |
| HRV | Nachtwerte mit Einzelmessungen; Tageswerte mit Baseline und Status |
| Puls | Intraday-Reihe pro Tag |
| Body Battery | Reihe und Ereignisse pro Tag |
| SpO2 | Einzel- und Stundenwerte |
| Gewicht/Körper | Gewicht, BMI, Fett, Wasser, Knochen, Muskeln, viszerales Fett, metabolisches Alter; Ziele |
| Fitness | VO2max, Fitness Age, Pulszonen |
| Ernährung | Food Logs pro Tag |
| Zyklus | Zusammenfassung und Tagesansicht |
| Profil | Einstellungen, darunter `displayName` und `timeZone` |

**Fehlt** [P]:
- Training Readiness, Training Status (Load), Recovery Time, Race Predictions
- Intraday-Reihen für Stress und Atmung
- Blutdruck, Hauttemperatur

Ob die FIT-Dateien Garmin-eigene Felder wie VO2max oder Recovery enthalten, ist unklar. [U]

## 4. Konto-ID für die Prüfung „gehört der Token noch zum selben Konto?“

- Es gibt **keinen eigenen Endpunkt für die Nutzer-ID.** [P]
- Viele Antworten enthalten aber `userProfilePk`, z. B. Schlaf, Puls und Tageswerte. Aktivitäten enthalten `userProfileId`. [P]
- **Vorschlag [I]:**
  - Bei jedem Lauf `dailysummaries` für einen Tag abrufen und `userProfilePk` mit dem gespeicherten Wert vergleichen.
  - Prüfen, ob das JWT einen Subject-Claim mit der ID trägt [U]. Das wäre noch günstiger, weil es keinen Extra-Aufruf braucht.

## 5. Zeitzonen

- Meist kommen Wertepaare `…GMT` und `…Local`. **Ein Offset-Feld gibt es nicht.** [P]
- Aktivitäten haben zusätzlich ein Zeitzonenobjekt (`timeZoneUnitDTO`), `calendarDate` ist der lokale Tag, das Profil enthält `timeZone`. [P]
- Ausnahmen [P]:
  - HRV `createTimeStamp` hat weder Offset noch `Z`.
  - Atmung hat nur einen GMT-Wert.
- **Vorschlag [I]:**
  - Den Offset aus Local minus GMT berechnen.
  - Die IANA-Zone bei Aktivitäten aus dem Zeitzonenobjekt nehmen, sonst aus der Profil-Zeitzone mit Kennzeichnung „angenommen“.
  - Die Rohdaten bleiben ohnehin unverändert. Die Ableitung ist Sache späterer Bausteine.
- **Nebeneffekt:** Garmin könnte auch für Hevy-Workouts die Zeitzone zum Zeitpunkt liefern, weil Garmin weiß, wo du warst.

## 6. Rate Limits

- Für die Personal API ist **keine Zahl veröffentlicht.** [P] Drosseln ohne Vorwarnung ist erlaubt. [S]
- Beobachtet [S]:
  - ca. 300 Anfragen im Abstand von 0,3 s ohne Drosselung.
  - Berichte über ca. 100 Anfragen pro Minute, danach 429 mit `retryInSeconds`.
- **Folge [I]:**
  - Anfragen bewusst langsam stellen, etwa eine pro Sekunde.
  - Bei 429 `retryInSeconds` beachten, sonst mit wachsender Wartezeit erneut versuchen.
  - Den Erstimport auf mehrere Läufe verteilen. Er ist sowieso als „in Blöcken, fortsetzbar“ gefordert.

## 7. Manueller Export als Rückfallebene

- Garmin Connect → Account Data Management → „Export Your Data“. Der Link kommt per E-Mail, meist innerhalb von 48 h. [P]
- Format [S]:
  - Ein ZIP mit dem Ordner `DI_CONNECT/`.
  - Darin JSON-Dateien zu Aktivitäten, Schlaf, Tageswerten und Metriken, **inkl. Training Readiness**.
  - Dazu verschachtelte ZIPs mit den FIT/GPX-Originalen.
- Ordnernamen schwanken, ein Datenwörterbuch gibt es nicht.
- **Nutzen [I]:** Damit ließe sich später einmalig ein Erst-Import machen, etwa für FIT-Dateien, ältere Historie und Training Readiness. Das passt zur geplanten Quelle „manueller Datei-Import“.

## 8. Inoffizielle Bibliotheken – mit Risikohinweis

| Bibliothek | Lizenz | Status | Anmeldung |
|---|---|---|---|
| garth (matin) | MIT [P] | **eingestellt** („DEPRECATED“). Seit März 2026 blockiert Garmin den Login mit 429. [P] | – |
| python-garminconnect (cyberjunky) | MIT [P] | aktiv, v0.3.21 vom 28.11.2026 [P] | Benutzername + Passwort über die interne Mobile-SSO, MFA unterstützt, Tokens als Datei. Setzt `curl_cffi` ein, um TLS-Fingerprinting zu umgehen. [P]/[I] |

**Risiken:**
- Die Bibliotheken nutzen nicht freigegebene, interne Schnittstellen der Garmin-App.
- Garmin blockiert diesen Weg aktiv (Cloudflare, 429, TLS-Fingerprinting). In 2026 gab es dadurch mehrere Ausfälle. [P]/[S]
- Den Wortlaut der Garmin-Nutzungsbedingungen zu automatisiertem Zugriff konnten wir nicht lesen, die Seite lädt per JavaScript. [U]
- Ein Verstoß und eine Kontosperre sind möglich.
- Gespeichert werden müssten das **Garmin-Passwort** oder langlebige Refresh-Tokens. Das ist ein deutlich stärkeres Geheimnis als ein zeitlich begrenzter, nur lesender Personal-Schlüssel.
- Lizenzrechtlich (MIT) wäre die Bibliothek zulässig.

**Empfehlung [I]:** In Baustein 1 nicht verwenden. Fehlende Werte wie Training Readiness lieber über den manuellen Export holen. Ein eigener inoffizieller Adapter höchstens später, als bewusst getrennte, abschaltbare Quelle.

## 9. Strukturtest (2026-12-01)

Der Strukturtest (`sources/garmin/probe.py`, `manage.py probe_garmin`) hat nur Feldnamen, Wertarten, Zähler und Statuscodes ausgegeben, keine Inhalte. Er lief aus dem Worker-Container. Ergebnisse, alle [P] (beobachtet):

- **Token:**
  - Der Austausch Schlüssel → Bearer-Token funktioniert wie dokumentiert.
  - Die Antwort ist ein JWT als `text/plain`, gültig genau 24 h.
  - Claims: `client_id`, `client_type`, `client_ecosystem`, `garmin_guid` (UUID), `scope` (5 Einträge), `revocation_eligibility`, `managed_status`, `iss`, `iat`, `exp`, `jti`.
  - **Kein Claim entspricht `userProfilePk`.** Das beantwortet offenen Punkt 2: Die Konto-ID kommt aus einem Datenabruf. `garmin_guid` wäre ein Kandidat, ist aber nicht dokumentiert.
- **Konto-ID:** `userProfilePk`, `userProfilePK`, `userProfileId`, `userId` und (bei Aktivitäten) `ownerId` tragen überall denselben Wert.
- **Keine Rate-Limit-Header,** weder beim Token noch bei Datenabrufen. Rund 200 Anfragen im Sekundentakt liefen ohne Drosselung.
- **Gemessene maximale Fensterlänge** (Tage, inklusive Start- und Endtag). Darüber antwortet Garmin mit HTTP 400.

  | Endpunkt | erlaubt | abgelehnt |
  |---|---|---|
  | Tageswerte, HRV-Tageswerte, Gewicht, VO2max, Aktivitäten | ≥ 366 | – |
  | Schlaf (Bereich) | 32 | 90 |
  | Body Battery, Flüssigkeit | 31 | 32 |
  | Schritte, Stress | 28 | 29 |

- **Historie** (Anzahl nicht leerer Werte je Tag, Abfrage vor N Tagen):
  - **Werte über den Tag verfallen nach etwa 2–5 Monaten:**
    - Puls nach ein bis drei Monaten, SpO2 nach drei bis fünf Monaten, HRV-Einzelmessungen nach gut einem Monat. Danach bleiben die Tageswerte.
  - **Tageswerte und Schlaf** reichen mindestens 2 Jahre zurück.
  - Das bestätigt Abschnitt 2: **Der Garmin-Import muss früh und dauerhaft laufen,** sonst gehen die Werte über den Tag verloren.
- **Leere Tage:**
  - Tage ohne Werte (in der Zukunft oder vor Beginn der Historie) liefern meist HTTP 200 mit einem Objekt, das nur Datum und Konto-ID enthält.
  - HRV antwortet stattdessen mit HTTP 204.
  - Der Menstruationszyklus antwortet ohne Daten mit 204.
- **Zeit:**
  - GMT- und Local-Zeiten kommen ohne Offset als Text (`2026-…T…:…:….0`) oder als Millisekunden (Schlaf).
  - Die Profileinstellungen enthalten `timeZone` als gültige IANA-Zone.
  - Nur das Aktivitäts-Detail enthält `timeZoneUnitDTO.timeZone`, ebenfalls eine gültige IANA-Zone. Die Aktivitätsliste enthält keine Zone.
- **Aktivitäten:**
  - Die Liste ist nach Startzeit absteigend sortiert.
  - `limit=101` geht, bei `limit=1000` kommt HTTP 500.
  - Blättern mit `start` funktioniert.
  - `endDate` ist inklusiv und gilt für den lokalen Starttag.
  - Die Liste enthält deutlich mehr Felder als das Detail (66 nur in der Liste, 8 nur im Detail, darunter die Zeitzone). Ein Teil der Aktivitäten trägt Start- und Endkoordinaten.
- **Schlaf:** Der Bereichsabruf `dailySleepSummariesByDate` liefert dieselben Felder wie der Abruf je Tag (dazu `breathingDisruptionSeverity`). Wir brauchen also nur eine Anfrage je 31 Tage.
- Ein ungültiges Bearer-Token gibt HTTP 401. Ein Bereich mit Ende vor Start gibt HTTP 400.

## 10. Adapter (umgesetzt 2026-12-01)

`src/sources/garmin/adapter.py`, Version 1.

- **Eigener schlanker Client mit httpx** statt Garmins Beispiel-Client:
  - Der Beispiel-Client braucht `requests` als zusätzliche Abhängigkeit.
  - Er speichert Tokens in Dateien.
  - Er passt nicht zu unserer Fehler- und Rate-Limit-Logik.

  Unser Client nutzt nur die Pfade daraus, also keine Übernahme von Code. Ändert Garmin die API, passen wir selbst an (ADR-0005, Nachtrag).
- **Token:** Der Worker tauscht den Schlüssel gegen ein Bearer-Token.
  - Das Token liegt nur im Speicher des Worker-Prozesses, unter einem Hash des Schlüssels.
  - Es wird eine Stunde vor Ablauf erneuert und bei HTTP 401 einmal neu geholt.
  - In der Datenbank steht nur der verschlüsselte Schlüssel.
- **Datenarten,** alle per Zeitfenster (Strategie `time_window`):

  | Datenart | Abruf | Fenster | Schlüssel |
  |---|---|---|---|
  | `daily_summaries` | `usersummary-service/v2/dailysummaries` | 90 Tage | Kalendertag |
  | `sleep` | `dailySleepSummariesByDate` | 31 Tage | Kalendertag |
  | `stress` | `stats/stress/daily` | 28 Tage | Kalendertag |
  | `body_battery` | `bodyBattery/reports/daily` (mit Tagesreihe) | 31 Tage | Kalendertag |
  | `hydration` | `stats/hydration/daily` | 31 Tage | Kalendertag |
  | `vo2max` | `maxmet/daily` | 90 Tage | Kalendertag |
  | `heart_rate` | `dailyHeartRate`, je Tag (Werte alle 2 min) | 7 Tage | Kalendertag |
  | `hrv` | `hrv/{Tag}`, je Tag (mit Einzelmessungen) | 7 Tage | Kalendertag |
  | `spo2` | `spo2acclimation/{Tag}`, je Tag | 7 Tage | Kalendertag |
  | `activities` | Aktivitätssuche, 100 je Seite | 90 Tage | `activityId` |

- **Fenster und Überlappung:**
  - Die Fenster sind Kalendertage in Europe/Berlin.
  - Jeder Lauf holt die letzten 3 Tage neu (Aktivitäten: 7 Tage). So kommen nachträglich synchronisierte Werte und der laufende Tag vollständig an.
- **Leere Tage** werden nicht gespeichert.
- **Zeit:**
  - `occurred_at` ist der GMT-Start, wenn die Antwort einen hat (Schlaf, Puls, Body Battery, Aktivitäten).
  - `occurred_tz` bleibt leer. Die Rohdaten enthalten GMT und Local, der Offset lässt sich also später ableiten.
- **Nicht abgerufen (vorerst):**
  - Aktivitäts-Details (Zeitzone) und FIT-Dateien. FIT-Dateien gehören zu `raw_file`, dafür braucht es einen eigenen ADR (ADR-0007).
  - Gewicht: Struktur noch nicht geprüft.
  - Schritte: stecken schon in den Tageswerten.
  - Ernährung, Fitnessalter, Zyklus, Ziele, Pulszonen, Profil.
- **Löschungen** an der Quelle bemerken wir bei Garmin nicht: Es gibt weder Löschereignisse noch einen Vollabgleich. Die gemeinsame Logik für Zeitfenster kennt noch kein „fehlt zweimal“.

## Offene Punkte zu Garmin

1. ~~Zusatzbedingungen~~: geklärt.
2. ~~Konto-ID im JWT~~: Das JWT trägt sie nicht, wir nehmen `userProfilePk` (Abschnitt 9).
3. ~~Historientiefe~~: gemessen (Abschnitt 9). Die Werte über den Tag verfallen nach etwa 2–5 Monaten.
4. Die Laufzeit des Schlüssels (max. 1 Jahr) soll in der Statusanzeige stehen, mit Warnung kurz vor Ablauf. Die API nennt das Ablaufdatum nicht. Wir könnten es beim Verbinden abfragen und speichern. Bis dahin erinnert Garmin per E-Mail.
5. ~~Beispiel-Client oder eigener Client~~: eigener Client mit httpx (Abschnitt 10).
6. Gelöschte Aktivitäten erkennen: Dafür braucht es einen regelmäßigen Abgleich über ein langes Fenster und in der Sync-Logik die Regel „fehlt zweimal“ auch für Zeitfenster.
7. Gewicht und Aktivitäts-Details (Zeitzone) nachrüsten, sobald es Bedarf und Beispieldaten gibt.

## Quellen

Primär (Garmin):
- https://developer.garmin.com/gc-developer-program/overview/
- https://developer.garmin.com/gc-developer-program/personal/personal-api
- https://developer.garmin.com/gc-developer-program/personal/personal-faq/
- https://developer.garmin.com/gc-developer-program/personal/swagger-docs/
- https://developer.garmin.com/gc-developer-program/enterprise/health-api/
- https://github.com/garmin/connect-personal-api-python
- https://developerportal.garmin.com/sites/default/files/OAuth2PKCE.pdf
- https://www8.garmin.com/en-US/GARMINCONNECTDEVELOPERPROGRAMAGREEMENT/GARMINCONNECTDEVELOPERPROGRAMAGREEMENT_EN.pdf
- https://support.garmin.com/en-US/?faq=W1TvTPW8JZ6LfJSfK512Q8
- https://support.garmin.com/en-US/?faq=q22kMdCbU23NUT2Wmspz16

Bibliotheken:
- https://github.com/matin/garth (und Issue #217)
- https://github.com/cyberjunky/python-garminconnect

Sekundär:
- https://www.dcrainmaker.com/2026/10/garmin-connect-api-revamps-connect-developer.html
- https://the5krunner.com/2026/10/22/garmin-personal-api/
- https://the5krunner.com/2026/10/14/garmin-api-intervals-third-party-apps/
- https://github.com/ryanbr/noop/issues/2924
- https://openwearables.io/docs/providers/garmin-api-integration.md
- https://openwearables.io/blog/garmin-api-push-notifications-how-callback-sync-works.md
- https://forums.garmin.com/apps-software/mobile-apps-web/f/garmin-connect-web/433892/tls-fingerprinting-blocks-third-party-clients/2022512
- https://takeoutday.org/guides/how-to-export-garmin-connect-data
