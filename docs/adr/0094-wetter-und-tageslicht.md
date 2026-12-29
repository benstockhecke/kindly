# ADR-0094: Wetter und Tageslicht (Open-Meteo, Kachelmannwetter)

- Status: Angenommen
- Datum: 2026-12-07

## Kontext

Ben möchte Wetterdaten in kindly haben: Sonnenauf- und -untergang, UV-Strahlung, Lichtintensität, Bewölkung, Wetterumschwünge, Luftdruck und so weiter. Wer ein Plus-Abo bei Kachelmannwetter hat, soll dessen API nutzen können, und diese Quelle soll dann vorgehen.

## Entscheidung

### Open-Meteo als Grundquelle

- **Zugang:** kostenlos, ohne Schlüssel. Die Daten stehen unter CC BY 4.0; die Quellenangabe steht in der Beschreibung des Datentyps.
- **Ort:** Die Person gibt Ort oder Postleitzahl ein. kindly sucht den Ort über die Geocoding-Schnittstelle von Open-Meteo und sendet danach nur Koordinaten, die auf 0,1° gerundet sind (etwa 10 km). Über die Person geht nichts mit.
- **Werte je Tag:**
  - Höchst-, Tiefst- und Mitteltemperatur;
  - Niederschlag;
  - Sonnenscheindauer und Tageslänge;
  - Uhrzeit von Sonnenauf- und -untergang;
  - UV-Index (Höchstwert);
  - Lichtmenge als Sonneneinstrahlung in MJ/m²;
  - Bewölkung, Luftdruck, Luftfeuchtigkeit, Windspitze.
- **Wetterumschwung:** neuer Wert „Luftdruck-Änderung zum Vortag“.
- **Woher die Tage kommen:**
  - Die letzten 80 Tage holt kindly aus der Vorhersage-Schnittstelle. Diese Werte werden noch ein paar Tage korrigiert, deshalb überlappen die Abrufe um 4 Tage.
  - Ältere Tage kommen aus dem Archiv (ERA5-Reanalyse). Das Archiv kennt keinen UV-Index; kindly lässt den Wert dann leer und erfindet nichts.
- **Herkunft:** „Schätzung“, denn es sind Modellwerte.

### Kachelmannwetter mit eigenem Schlüssel

- **Zugang:** Die API ist laut Kachelmannwetter im Plus-Abo als Hobby-Paket enthalten. Den Schlüssel erzeugt die Person unter accounts.meteologix.com.
- **Station:** kindly nimmt die nächste aktive Wetterstation im Umkreis von 30 km zu den gerundeten Koordinaten.
- **Werte:** die Tageswerte der Station der letzten 7 Tage. Ältere bleiben gespeichert, so entsteht mit der Zeit ein Verlauf.
  - Temperatur, Niederschlag, Luftdruck und seine Änderung, Luftfeuchtigkeit, Wind, Globalstrahlung.
  - Umgerechnet werden kJ/m² in MJ/m² und Knoten in km/h.
- **Vorrang:** Die Herkunft ist „App“, also gemessen. Damit geht der Wert eines Tages nach der üblichen Regel vor dem Modellwert von Open-Meteo. Tageslänge und Sonnenzeiten liefert weiter Open-Meteo.

### Einordnung

- **Bereich:** neuer Bereich „Wetter und Tageslicht“ (`environment`) für Werte, Teilen und Assistent.
- **Analysen:** Die Wetterwerte sind eine eigene Familie. Sie werden nie untereinander gepaart, aber mit Schlaf, Stimmung, Schmerz und Aktivität.
- **Zeitliche Muster:** Wetterwerte sind dort ausgenommen (ADR-0095), denn dass der Winter kälter ist, sagt nichts.

## Konsequenzen

- **Vor einer Vermarktung:**
  - Open-Meteo ist kostenlos nur für nicht-kommerzielle Nutzung; kommerziell braucht es ein Abo.
  - Die Nutzungsbedingungen der Kachelmannwetter-API sind zu prüfen.
- **Grenze bei Kachelmannwetter:** Je nach Abo ist die Zahl der Orte für Stationsdaten begrenzt.
- **Ungetestet gegen die echten Dienste.** Die Antwortformate stammen aus der OpenAPI-Beschreibung von Kachelmannwetter und aus Probeabfragen bei Open-Meteo.

## Nachtrag 2026-12-20: Kachelmann geprüft

Ben: „Kachelmannwetter funktioniert nicht.“ Die Verbindung stand auf „braucht Aufmerksamkeit“ mit HTTP 403.

- **Ursache:** Mit einem Plus-Schlüssel geprüft: Die Stationssuche antwortet mit einem Umkreis bis 25 km, ab 29 km kommt immer 403, egal wo. kindly suchte mit 30 km, deshalb scheiterte jede Suche. Ein falscher Schlüssel gibt 401. Werte einer Station außerhalb der API-Standorte geben 403.
- **Jetzt:** Die Suche läuft mit 25 km, nach einer 403 noch einmal mit 10 km. Ist eine Station nicht lesbar, versucht kindly die nächste (höchstens fünf). „Verbunden“ heißt erst, wenn Werte wirklich lesbar sind. Koordinaten werden auch deutsch geschrieben erkannt („52,521 13,409“), mit °/N/O und aus Karten-Links. Ein Stadtteil, den der Ortsdienst nicht kennt („Musterstadt-Nord“), wird über seine Stadt gefunden. Die Meldung bei 403 sagt, ob Ort oder Koordinaten benutzt wurden und was zu tun ist.
- **Geprüft:** Koordinaten in beiden Schreibweisen und der Ortsname ergeben eine Station mit Messwerten. Der Schlüssel liegt nirgends gespeichert.
- Die Migration `sources.0027` (v0.70.2) prüft die festhängende Verbindung nach dem Update einmal neu.

## Nachtrag 2026-12-21: Den Ort einzeln ändern

Ben: „für kachelmannwetter benötige ich als Nutzer ebenfalls eine Möglichkeit den Ort … anzugeben. für das andere kann dann auch eine andere … wie open meteo zurückgegriffen werden.“

- **Vorher:** Der Ort stand zusammen mit dem Schlüssel in den verschlüsselten Zugangsdaten. Nur der Worker kann sie lesen (ADR-0006). Wer den Ort ändern wollte, musste deshalb den Schlüssel neu eintippen. Die Seite konnte den Ort auch nicht anzeigen.
- **Jetzt:** Jede Quelle mit einem Ort (Kachelmannwetter, Wetter) hat „Ort ändern“. Der Ort liegt verschlüsselt in `SourceConnection.options["place"]`, mit dem Schlüssel der Notizen (ADR-0041). Web und Worker können ihn lesen. Der Worker legt ihn über den Ort in den Zugangsdaten (`sources/places.py`). Die Quelle wird danach sofort neu geprüft. Wer den Schlüssel mit einem Ort neu speichert, ersetzt damit den einzeln geänderten Ort. Beim Wetter, das nur einen Ort braucht, ersetzt „Ort ändern“ den Knopf „Schlüssel ändern“.
- **Ort und Station sind kein Konto:** Bei Quellen aus `crypto.NOT_ACCOUNTS` galt ein anderer Ort oder eine andere Station bisher als „anderes Konto“. Das stoppte den Abruf. Heute wird der neue Wert einfach übernommen. Das betrifft auch den Fall, dass die nächste Station nicht lesbar ist und kindly die übernächste nimmt.
- **Die Aufteilung bleibt:** Kachelmann liefert die gemessenen Tageswerte am eigenen Ort. Vorhersage, Tageslicht und Tage ohne Messung kommen weiter von Open-Meteo, mit dessen eigenem Ort. Gibt es für einen Tag beide Werte, zählt die Messung zuerst.
