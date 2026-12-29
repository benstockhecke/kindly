# ADR-0100: Langsame Seiten: JIT aus, Aufbereitung zwischenspeichern

- Status: Angenommen
- Datum: 2026-12-07

## Kontext

Laut Architekturdurchsicht rechnen die Analyse-Seiten beim Seitenaufruf im Webprozess mit pandas (`boards.compute`). Der Auftrag (Teil D) lautete: zuerst messen, dann zwischenspeichern, was spürbar dauert.

**Messung auf dem Entwicklungssystem**, mit einem Konto mit rund 20.000 Werten und 22.000 Tageswerten der Analyse. Es wurden nur Zeiten erfasst, keine Werte. Die Zahlen sind Mediane aus drei Aufrufen, gemessen mit `manage.py shell` und dem Testclient im Webcontainer.

| Seite | vorher | ohne JIT (Test) | nach dem Deploy (v0.6.9) |
|---|---|---|---|
| Startseite | 2.098 ms | 622 ms | 466 ms |
| Meine Werte | 1.696 ms | 618 ms | 270 ms |
| Analyse, Übersicht | 293 ms | 289 ms | 152 ms |
| Analyse, Reiter (Seite) | 118–166 ms | 99–135 ms | 80–98 ms |
| Analyse, Reiter (Daten, `boards.compute`) | 59–94 ms | 67–99 ms | 36–64 ms |

Die Rechnung mit pandas ist also nicht das Problem. Langsam waren Startseite und Werteseite, und zwar in derselben einzigen Abfrage:

- auf der Startseite `SELECT DISTINCT concept FROM observation`,
- auf der Werteseite das Lesen aller Tageswerte.

Beide Abfragen dauerten je 1,07 s. Der Abfrageplan zeigt, dass PostgreSQL 20.000 Zeilen in 20 ms liest und **1,02 s mit JIT-Kompilierung** verbringt. Die Regeln der Row-Level Security mit ihren Unterabfragen für Freigaben lassen den Planer die Kosten stark überschätzen (667.000 statt weniger tausend). Dadurch springt der JIT an, der für lange Auswertungen großer Tabellen gedacht ist.

Danach bleibt auf der Startseite vor allem das Aufbereiten der täglich gefundenen Zusammenhänge: 1.131 Befunde in Sätze und Gruppen, etwa 0,2 s.

## Entscheidung

1. **JIT aus** für alle Verbindungen der Anwendung (`config/settings.py`, `OPTIONS: -c jit=off`).
   - kindly stellt kurze Abfragen je Person. Lange Auswertungen über viele Personen gibt es nicht.
   - Die Einstellung gilt für alle Prozesse: Web, Worker, Assistent, Housekeeping.
2. **Die Aufbereitung eines fertigen Analyselaufs wird im Prozess zwischengespeichert** (`analysis.present.discovery_of`).
   - Ein fertiger Lauf ändert sich nie mehr. Der Schlüssel ist eindeutig: Lauf (Id, Version des Rechenwegs, Fertigstellung), Version der Aufbereitung, Sprache.
   - Neue Daten führen über die tägliche Analyse (Auftrag `analysis.daily`, ADR-0099) zu einem neuen Lauf und damit zu einem neuen Schlüssel.
   - Höchstens 32 Seiten je Prozess.
   - Nur im Arbeitsspeicher. Es wird nichts in eine Datenbank oder Datei geschrieben, vor allem nicht in den Django-Cache, der in der Konten-Datenbank liegt (ADR-0008).
3. **Kein Zwischenspeicher für `boards.compute`.**
   - Unter 100 ms, und jede Änderung an einem Reiter will ein frisches Ergebnis.
   - Ein gespeichertes Ergebnis bräuchte eine eigene Tabelle und einen Auftrag zum Neurechnen. Für diese Zeiten lohnt sich das nicht.
4. **pandas, SciPy und statsmodels** lädt der Webprozess beim Start nicht. Das ist geprüft: Nach dem Laden aller URLs ist keines der Pakete importiert, weil die Importe schon in den Funktionen stehen.
   - pandas kommt erst mit dem ersten Diagramm dazu, auf der Startseite oder in der Analyse.
   - Um auch das zu vermeiden, müssten alle Diagramme vorab im Worker gerechnet werden. Das wäre aus demselben Grund wie in Punkt 3 der falsche Tausch.

## Konsequenzen

- Die Startseite ist etwa 4,5-mal, die Werteseite etwa 6-mal so schnell; auch die Analyseseiten sind etwas schneller.
- Wird eine Abfrage künftig wirklich groß, etwa eine Auswertung über alle Personen in der Verwaltung, kann sie den JIT für sich selbst wieder einschalten (`SET LOCAL jit = on`).
- Gemessen wurde nur mit einem Konto. Mit mehr Daten je Person wächst vor allem das Lesen der Tageswerte; dann lohnt eine neue Messung.
