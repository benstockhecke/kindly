# ADR-0025: Trendanalyse, zuschaltbare Ebenen und weitere Diagrammarten

- Status: Angenommen (2026-12-03, Ben: „in den Diagrammen fehlen mir noch zuschaltbare Trendwerte und gleitende Mittelwerte. Weiterhin hätte ich gerne andere Diagrammtypen wie Boxplot etc. auch allgemein eine Trendanalyse sollte machbar sein.“)
- Datum: 2026-12-03
- Baut auf: [ADR-0019](0019-diagramme-ohne-bibliothek.md), [ADR-0021](0021-analyse-arbeitsflaeche.md), [ADR-0023](0023-erkunden-und-muster.md)
- Geändert durch: [ADR-0105](0105-statistik-kalibriert.md)

## Entscheidung

1. **Ebenen über einem Zeitverlauf**, je Diagramm zuschaltbar (Tab-Editor, „Erkunden“, Diagramm-Widget der Startseite nur Trendgerade):
   - **bis zu zwei gleitende Mittelwerte** aus 3, 7, 14, 28, 56, 90 Tagen (nachlaufend, wie bei intervals.icu). Mit Tagesfilter (z. B. nur Trainingstage) mitteln sie nur die behaltenen Tage und laufen über alle Tage durch;
   - **Trendgerade** nach Sen mit Mann-Kendall-Test (Punkt 3), blass, wenn kein klarer Trend;
   - **Trendkurve** (LOESS, Cleveland 1979; 30 % der Tage je Punkt, robust gegen Ausreißer) für Trends, die biegen.
   - Sind Ebenen an, werden die Tageswerte blass. Unter dem Diagramm stehen eine Legende der Linienarten und je Wert das Testergebnis (Steigung pro 30 Tage, 95-%-Bereich, p). Farben bleiben beim Wert, die Linienart unterscheidet die Ebenen. Es gibt nie eine zweite Achse.
2. **Neue Diagrammarten** (Tabs und „Erkunden“, auch als Startseiten-Widget über einen Tab):
   - **Boxplot** (Tukey) je Zeitraum, Wochentag, Monat oder Woche. Mehrere Zeiträume stehen nebeneinander. Unter 5 Tagen gibt es keinen Kasten, sondern die Tage selbst.
   - **Verteilung** (Histogramm, Klassen nach Freedman-Diaconis, 6–40): Anteil der Tage in %, damit Zeiträume verschiedener Länge vergleichbar sind; Median als Markierung.
   - **Kalender-Heatmap**: ein Wert, ein Jahr je Block (höchstens 5 Jahre), 7 Stufen einer Farbe zwischen dem 2. und 98. Perzentil. Die Stufen sind aus der Wertfarbe und der Fläche gemischt, sodass hell und dunkel aus denselben Regeln entstehen.
   - Tabelle und Boxplot können jetzt auch **je Wochentag** gruppieren.
3. **Trendtest: Mann-Kendall mit Korrektur über die effektive Stichprobengröße** (Yue & Wang 2004, AR(1)-Annahme, Lag-1-Autokorrelation des trendbereinigten Verlaufs mit Bias-Korrektur nach Yue et al. 2002), **Steigung nach Sen** (1968) mit Bereich aus derselben Varianz (Gilbert 1987).
   - Über 400 Tage rechnet der Test auf Wochenmitteln (Wochen mit mindestens 4 Tagen), weil er alle Punktpaare vergleicht.
   - Warum nicht Hamed & Rao (1998, nur signifikante Lags)? In eigener Simulation mit autokorreliertem Rauschen ohne Trend gab es damit 13–23 % Fehlalarme statt 5 %. Mit der gewählten Korrektur waren es 3–7 %. Ein Test hält das fest (`test_trend_test_finds_a_trend_and_keeps_false_alarms_low`).
   - Die Muster-Ansicht nutzt Urteil und Steigung jetzt auch aus diesem Test und zeichnet die Sen-Gerade. Die auffälligen Muster auf „Entdeckt“ bleiben bei ihrer bisherigen Regel (OLS mit Newey-West, ADR-0023); das wird angeglichen, wenn die Entdeckung das nächste Mal überarbeitet wird.
4. **Rezept „Trendanalyse“** (Version 1): Trendtest für jeden Wert, der sich oft genug ändert (ohne Mehrtages-Mittel, die doppelt zählen würden). Darüber liegt die Falschentdeckungsrate nach Benjamini-Hochberg (Vorgabe 5 %), Zeitraum vorgegeben 365 Tage.
   - Ergebnis: Karten „steigend“ und „fallend“, sortiert nach Größe (Änderung über den Zeitraum in Standardabweichungen des Werts). Jede Karte hat einen Satz, ein Kleindiagramm aus Wochenmitteln mit Sen-Gerade und einen Link „Diesen Trend erkunden“, der „Erkunden“ mit Trendgerade und 28-Tage-Mittel öffnet.
   - Werte ohne klaren Trend stehen nur namentlich.
5. Wie bisher rechnet alles in Python (`analysis/methods.py`, `analysis/boards.py`), der Browser zeichnet (`boardcharts.js`). Keine neue Abhängigkeit: scipy und statsmodels sind schon da.

## Was wir dafür aufgeben

- Der Trendtest nimmt einen gleichgerichteten Trend an. Ein Wert, der erst steigt und dann fällt, gilt als „kein klarer Trend“; dafür gibt es die Trendkurve und die Niveauwechsel der Muster-Ansicht.
- Die Korrektur unterstellt eine AR(1)-Abhängigkeit. Bei Wochenrhythmen ist sie nur eine Näherung (die Wochenmittel über 400 Tagen mildern das).
- Zwei Trendverfahren im Haus, bis die Muster auf „Entdeckt“ umgestellt sind (Punkt 3).
- Der Kalender zeigt nur einen Wert; Zeiträume über 5 Jahre werden gekürzt.

## Quellen

- Mann 1945, Econometrica, https://doi.org/10.2307/1907187
- Sen 1968, J Am Stat Assoc, https://doi.org/10.1080/01621459.1968.10480934
- Yue & Wang 2004, Water Resour Manag, https://doi.org/10.1023/B:WARM.0000043140.61082.60
- Cleveland 1979, J Am Stat Assoc, https://doi.org/10.1080/01621459.1979.10481038
- Benjamini & Hochberg 1995, J R Stat Soc B, https://doi.org/10.1111/j.2517-6161.1995.tb02031.x
