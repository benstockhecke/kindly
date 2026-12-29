# ADR-0115: Lesepfade begrenzen

- Status: Angenommen
- Datum: 2026-12-08
- Auftrag: [auftrag-datenarchitektur-2026-12-08.md](../auftrag-datenarchitektur-2026-12-08.md), AP 4 (DA-09, DA-10, DA-11, DA-12, DA-21, DA-29)

## Kontext

Gemessen hat das Review:
- `/values/` brauchte bei 4,4-mal so vielen Daten 3,5-mal so lange.
- Die Startseite stellte 84 Abfragen und las 27.729 Messwert-Zeilen je Aufruf.
- `feature_value` wurde viermal am Tag vollständig gelöscht und neu geschrieben, auch ohne neue Daten.
- Die Fach-Startseite las die ganze Historie jeder Person, mit einer Freigabe-Prüfung je Zeile.
- Die Entdecken-Analyse dekomprimierte alle Garmin-Rohdaten, um Gerätewechsel zu finden.

## Entscheidung

1. **Zeitfenster (DA-09):**
   - **„Meine Werte“:** liest das Fenster der Seite (365 Tage). Letzter Tag und Zahl der Tage je Wert kommen per SQL-Aggregat (`_window`). Werte, deren letzter Tag älter ist (etwa ein Laborwert), werden nur mit diesem einen Tag gelesen.
   - **Startseite:** die Wert-Widgets ebenso. Der Wochenrückblick liest 15 Tage.
   - **Diagramme und Arbeitsfläche:** lesen den Zeitraum ihrer Perioden plus 60 Tage Vorlauf für gleitende Mittel (`boards.since_of`). Bei „alles“ bleibt es bei allem.
   - **Beobachtete Trends:** lesen ihre längste Spanne.
2. **„Welche Werte habe ich“:**
   - Ein rekursiver Loose Index Scan (`core.rls.distinct_of`) springt im Index von Code zu Code, statt jede Zeile zu lesen. Er gilt für Messwerte und gespeicherte Merkmale.
   - Eine eigene Übersichtstabelle (erste Alternative im Auftrag) ist damit nicht nötig. Sie müsste bei jedem Ersetzen gepflegt werden.
3. **Abfrage-Budget (DA-10):**
   - **Katalog:** einmal je Prozess und Minute geladen (`health.models.catalogue`). Eine Änderung im selben Prozess leert ihn sofort. Die Merkmalsliste hängt an derselben Fassung.
   - **Widget „Datenquellen“:** drei gruppierte Abfragen statt drei bis vier je Verbindung.
   - **Tagesanalysen:** Lesen und Anstoßen sind getrennt (`schedule.daily_runs`). Eine Abfrage findet die Aufträge ohne Ergebnis-JSON, eine zweite lädt nur die gezeigten Ergebnisse. Angestoßen wird nur, wenn heute noch keiner lief.
   - **Kein Löschen bei GET:** Alte Läufe löscht der Worker (`forget_older`, nächtlicher Lauf).
   - **`/analysis/`:** lädt die Liste der eigenen Läufe ohne Ergebnis.
   - **Tests:** `tests/test_query_budget.py` legt Grenzen je Seite fest (`/` 40, `/values/` 30, `/analysis/` 30, `/sources/` 25) und prüft, dass `/values/` nach 3 Jahren nicht mehr Zeilen liest als nach einem.
4. **`feature_value` nur bei neuem Datenstand (DA-11):**
   - Die Datenstand-Marke (`data_mark`) setzt sich zusammen aus Anzahl und neuester ID der Messwerte und Episoden, Quellen-Reihenfolge, Merkmalsversionen und Tag. Sie steht an `analysis_schedule`.
   - Bei gleicher Marke entfällt der Neuaufbau.
   - Sonst schreibt der Worker nur Unterschiede: `INSERT … ON CONFLICT DO UPDATE` für Neues und Geändertes, `DELETE` für Verschwundenes.
   - Test: Ein zweiter Lauf ohne neue Daten schreibt keine Zeile.
5. **Fach-Startseite (DA-12):**
   - Sie liest je Person 90 Tage (`present.HISTORY_DAYS`). Der letzte Tag mit Daten kommt bei Bedarf per Aggregat.
   - Die Freigabe-Policies für Messwerte und Episoden (Konto und Link) bestimmen die erlaubten Codes einmal je Abfrage (`kindly_shared_concepts()`, `kindly_guest_concepts()` in `(SELECT …)`: InitPlan), statt die Freigabe je Zeile zu prüfen. Die Regel ist dieselbe wie bisher (ADR-0037). Test: Der Plan enthält einen InitPlan und keinen SubPlan.
   - Offen bleibt, die Normalbereiche aus dem Tageslauf zu lesen statt im Request mit pandas. Das braucht eine Leseregel für `analysis_run` über die Freigabe. Mit dem Fenster von 90 Tagen ist die Rechnung je Person klein. Die Abnahme mit 50 Personen à 3 Jahren steht noch aus (siehe Nachtrag).
6. **Indizes (DA-21):**
   - Die Einzelindizes auf `subject_id` von `observation`, `episode`, `raw_record` und `feature_value` sind entfernt; zusammengesetzte Indizes mit `subject_id` vorne decken sie ab.
   - Neue Teilindizes für die Suchen des Workers über alle Personen: Dokumente und Packungsfotos mit Status „pending“, wartende Aktionen, Chats nach Alter.
   - Alles mit `CONCURRENTLY`.
   - Der Index `observation(concept)` bleibt. Er gehört zum Fremdschlüssel auf den Katalog und schützt das Löschen eines Konzepts.
7. **Gerätewechsel (DA-29):**
   - Die Gerätekennung steht als Spalte `raw_record.device` beim Import. Die Migration füllt sie einmal aus den vorhandenen Garmin-Daten.
   - `device_changes` liest keine Payloads mehr.

## Alternativen

- **Ergebnisse cachen (Redis, Django-Cache):** Gesundheitsdaten gehören nicht in den Cache der Konten-DB (ZUG-15). Ein eigener Cache-Dienst wäre ein weiterer Ort mit Gesundheitsdaten.
- **Tageswerte aus `feature_value` statt aus `observation` lesen:** Der Plan ist sinnvoll, aber der laufende Tag wird dort anders behandelt. Das ist ein eigener Schritt.

## Konsequenzen

- Der Katalog kann in anderen Prozessen bis zu einer Minute alt sein, wenn die Verwaltung ein Konzept ändert.
- Eine Seite, die neue Zeiträume braucht, gibt `since` mit. Die Budget-Tests zeigen, wenn eine Seite wieder alles liest.

## Regulatorik

Keine Änderung an Zweck, Daten oder Empfängern.
