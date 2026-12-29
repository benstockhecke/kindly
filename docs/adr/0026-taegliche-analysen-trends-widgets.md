# ADR-0026: Tägliche Analysen, Trend-Tab und Widgets für alles Sichtbare

- Status: Angenommen (2026-12-03, Ben: „die Analysen sollen automatisch tagesaktuell erstellt werden. der Begriff Auftrag soll nur softwareintern genutzt werden … die trendanalyseansicht scheint mir zu wenig aussagekräftig. hier wären signifikante (auffällige) oder vom Nutzer gewünschte trends mit geeigneten (und auch anpassbaren Zeiträumen) gewünscht. all die neuen diagrammtypen und Analysen sollen auch als widget verfügbar sein, das gilt für alles was der Nutzer sehen kann.“)
- Datum: 2026-12-03
- Baut auf: [ADR-0017](0017-analyse-engine.md), [ADR-0020](0020-analyseseite-zusammenhaenge-vergleich-rezepte.md), [ADR-0024](0024-startseite-mit-widgets.md), [ADR-0025](0025-trends-ebenen-diagrammarten.md)
- Geändert durch: [ADR-0105](0105-statistik-kalibriert.md)

## Entscheidung

1. **Täglich von selbst:** Jede Analyse, die keine Auswahl der Person braucht, rechnet kindly einmal am Tag mit allen Daten. Das sind „Zusammenhänge entdecken“, „Trendanalyse“, „HRV im Vergleich zum Normalbereich“ und „Schlafregelmäßigkeit“ (`analysis/views.py`, `DAILY`).
   - Angestoßen wird sie beim ersten Besuch des Tages auf Analyse-Seite, Trend-Tab oder Startseite, und sofort neu, wenn sich die Methode geändert hat (Rezept-Version). Ältere Tagesergebnisse werden gelöscht.
   - Ein nächtlicher Lauf für alle Personen ist bewusst nicht gebaut: Der Worker darf über Personen hinweg nur sehen, *dass* etwas wartet (ADR-0017). Bis man hinschaut, ändert sich ohnehin nichts.
2. **„Auftrag“ nur intern.** Im Code bleibt `AnalysisRun` ein Auftrag mit `requested_by` (Person, Dienst, kindly täglich). So kann später eine KI oder ein Dienst über eine Schnittstelle spontane Analysen anstoßen, ohne dass sich etwas ändert.
   - In der Oberfläche heißt es „Analyse“: „täglich · mit eigener Auswahl“, „Starten“, „Selbst gestartet“, „Über diese Analyse“, „Erstellt von …“, „Analyse löschen“.
   - Selbst starten ist optional. Es ist nötig für Analysen mit Auswahl (Y mit X, Y an Tagen mit und ohne X) oder für eigene Einstellungen (z. B. Trend nur über 60 Tage).
3. **Trendanalyse über mehrere Zeiträume** (Rezept Version 3). Jeder Wert wird über die letzten 30, 90 und 365 Tage und über alle Daten getestet.
   - „Alle Daten“ entfällt, wenn sie praktisch 90 oder 365 Tagen entsprechen. Ein Zeitraum zählt nur, wenn die Daten mindestens 80 % davon abdecken.
   - Die Falschentdeckungsrate gilt über alle Werte und Zeiträume zusammen.
   - **Auffällig:** ein klarer Trend, der den Wert um mindestens die Hälfte seiner üblichen Schwankung (0,5 Standardabweichungen) verändert hat. Je Wert zählt der Zeitraum, in dem er am größten ist.
4. **Neuer Tab „Trends“:**
   - **Auffällige Trends** als Karten mit echtem Diagramm: Tageswerte, gleitendes Mittel (7 Tage bis 120 Tage Zeitraum, sonst 28) und Trendgerade. Dazu ein Satz mit Richtung, Steigung pro 30 Tage, Gesamtänderung, 95-%-Bereich und p.
   - Der Zeitraum ist auf jeder Karte umschaltbar (30 T, 90 T, 180 T, 1 J, 2 J, Alle); Satz und Diagramm folgen sofort.
   - **Beobachtete Trends:** Werte mit selbst gewähltem Zeitraum. Sie stehen hier immer, auch ohne Auffälligkeit, und bekommen einen Knopf „Beobachten“ auf auffälligen Karten.
   - Gespeichert wird JSON je Person (`analysis_trend_list`, Row-Level Security, im Export).
   - Auf „Entdeckt“ stehen die drei stärksten Trends sowie „Erholung und Schlaf heute“ (HRV-Stand, Schlafregelmäßigkeit).
5. **Widgets für alles Sichtbare:**
   - Das **Diagramm-Widget** kann jede Diagrammart: Verlauf mit gleitenden Mitteln, Trendgerade und Trendkurve; X gegen Y mit Versatz; Boxplot; Verteilung; Kalender; Muster; Tabelle (Gruppierung wählbar).
   - Neue Widgets: **Trends** (auffällige oder beobachtete), **HRV im Vergleich zum Normalbereich** (Satz und Diagramm), **Schlafregelmäßigkeit** (Index und Monate) und **Selbst gestartete Analyse** (Kurzfassung einer eigenen Analyse).
   - Was schon da war: Werte, Diagramme aus Tabs, Zusammenhänge, Muster, Freigaben, Datenquellen, Schnelleingabe.
   - Das HRV-Diagramm liegt dafür jetzt in `boardcharts.js` (Art „band“) und wird von Analyse-Seite und Widget gemeinsam genutzt.

## Was wir dafür aufgeben

- Vier Tagesanalysen statt einer: mehr Arbeit für den Worker beim ersten Besuch des Tages (Sekunden, nicht Minuten). Die Ergebnisse sind bis zum Besuch vom Vortag.
- Ein auffälliger Trend über 30 Tage kann am nächsten Tag verschwinden: Das Fenster wandert mit. Wer einen Wert dauerhaft sehen will, beobachtet ihn.
- Die Schwelle „halbe übliche Schwankung“ war gesetzt; ADR-0027 macht sie einstellbar und begründet sie mit Studien.
