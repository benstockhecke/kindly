# ADR-0021: Analyse als Arbeitsfläche mit Tabs, Zeiträumen und Diagrammkarten

- Status: Angenommen (2026-12-02, Ben: „Ich stelle mir das eher so vor wie bei intervals.icu … Entwickle das einmal wie Du es empfehlen würdest. Die Seite soll übersichtlich und ansprechend sein.“)
- Datum: 2026-12-02
- Baut auf: [ADR-0019](0019-diagramme-ohne-bibliothek.md), [ADR-0020](0020-analyseseite-zusammenhaenge-vergleich-rezepte.md); ersetzt dessen Abschnitt 3 (Vergleich mit `?f=`)

## Kontext

Ben möchte die Analyse so nutzen wie die Vergleichsseite von intervals.icu. Recherche (Screenshots von Ben, Funktionsseiten, Forum):
- Dort gibt es Tabs mit frei zusammengestellten Diagrammkarten.
- Zeiträume (und Athleten) stehen als farbige Reihen in allen Diagrammen.
- Je Diagramm wählt man Art, Farbe, Filter, X- und Y-Feld mit Umrechnung, Breite und Position; es gibt CSV-Export.
- Dazu kommen Summentabellen je Woche, Monat oder Saison mit Veränderung zur Vorperiode.

## Entscheidung

1. **Tabs:**
   - „Entdeckt“ ist fest: die täglichen Zusammenhänge (ADR-0020) und die Rezepte.
   - Daneben stehen eigene Tabs (`analysis_board`, JSON je Person, Row-Level Security wie alle Gesundheitsdaten).
   - Beim ersten Mal entstehen Starttabs aus den vorhandenen Werten: „Schlaf und Erholung“, „Aktivität und Training“, „CPAP“.
   - Tabs lassen sich anlegen, umbenennen und löschen; höchstens 12.
2. **Zeiträume als Chips:**
   - bis zu vier Zeiträume: Vorgaben (30/90/365 Tage, dieses Jahr, letztes Jahr, alles) oder eigener Zeitraum;
   - jeder Zeitraum hat in jedem Diagramm seine Farbe (Kategorie-Plätze 1 bis 4, nie nach Rang);
   - im Verlauf liegen mehrere Zeiträume übereinander, auf der Achse „Tag im Zeitraum“.
3. **Diagrammkarten** (höchstens 12 je Tab) in einem Raster mit drei Spalten. Breite schmal, mittel oder ganz; verschieben, CSV-Export, Bearbeiten in einem Dialog:
   - **Verlauf:** bis zu vier Werte als Linie, Punkte oder Balken; untereinander mit eigener Skala oder (bei einem Zeitraum) auf einer gemeinsamen Skala. **Nie zwei y-Achsen.**
   - **X gegen Y:** Streudiagramm, Y wahlweise 0 bis 3 Tage später, mit den Worten der Analyse („in der Nacht darauf“). Dazu eine Trendlinie und die einfache Korrelation je Zeitraum mit Stärke in Worten und Zahl der Tage. Ausdrücklich als „ohne Bereinigung“ gekennzeichnet.
   - **Tabelle:** Mittelwerte je Zeitraum (mit Veränderung zum ersten), je Monat oder je Woche.
   - **Je Wert eine Umrechnung:** unverändert, 7-Tage-Mittel, Abweichung vom Normalwert (Median der 28 Tage davor), Logarithmus.
   - **Je Diagramm ein Filter der Tage:** alle, Trainingstage, Tage ohne Training, Mo–Fr, Sa/So.
4. **Rechnen in Python, Zeichnen im Browser:**
   - `analysis/boards.py` prüft jede gespeicherte Einstellung streng (nur bekannte Werte, Arten und Grenzen) und berechnet alles.
   - `static/js/board.js` zeichnet und bedient nur.
   - Die Seite spricht über zwei JSON-Adressen mit dem Server: Daten lesen, Einstellungen speichern (mit CSRF-Token).
   - Grund: Ben liest Python, nicht JavaScript; die Statistik bleibt prüf- und testbar.
5. **JavaScript ist für die Arbeitsfläche Pflicht** (Ben 2026-12-02). Ohne JavaScript bleibt nur der Hinweis. „Entdeckt“ funktioniert weiter ohne JavaScript.
6. **Keine Bibliothek** (wie ADR-0019): Streudiagramm, Balken und Tabelle kommen in den eigenen SVG-Baukasten (`chartkit.js`).
7. Entdeckte Zusammenhänge haben „Als Diagramm hinzufügen“: Das legt das Streudiagramm auf dem Tab „Zusammenhänge“ an.
8. Die Tabs gehören zum Datenexport (`analysis_boards`).

## Was wir dafür aufgeben

- **Nicht übernommen von intervals.icu:**
  - zweite y-Achse (täuscht leicht);
  - freie Formeln (später möglich, aber nur als geprüfte Ausdrücke auf dem Server);
  - Personen vergleichen (braucht Freigaben, später);
  - Zoomen mit der Maus.
- **Grenzen der Merkmale:** Die Werte der Arbeitsfläche sind die Merkmale der Analyse. Sie sind so aktuell wie die letzte tägliche Berechnung und tageweise; Reihen innerhalb eines Tages fehlen.
- **Änderungen sofort gespeichert:** Jede Änderung wird sofort gespeichert. Es gibt kein Rückgängig.
