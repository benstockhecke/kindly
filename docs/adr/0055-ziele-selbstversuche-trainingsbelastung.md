# ADR-0055: Ziele, Selbstversuche (N-of-1), Trainingsbelastung

- Status: Angenommen (Ben 2026-12-04)
- Datum: 2026-12-04

## Kontext

Engagierte Nutzer wollen Ziele verfolgen, eigene Hypothesen prüfen („schlafe ich ohne Kaffee am Nachmittag besser?“) und ihr Training steuern. Die Analyse-Engine kann Trends schon belastbar schätzen (Sen-Steigung, Mann-Kendall mit Autokorrektur).

## Entscheidung

1. **Ziele** (`goals.Goal`, eines je Wert):
   - Zielwert und optional ein Datum;
   - aktueller Stand als Mittel der letzten 7 Tage mit Wert;
   - Tempo als Sen-Steigung der letzten 8 Wochen pro Woche; daraus „in diesem Tempo etwa im …“;
   - nötiges Tempo bis zum Datum. Beim Gewicht ein Hinweis, wenn mehr als etwa 1 % des Körpergewichts pro Woche nötig wäre.
   - Erreichbar über „Meine Werte“.
2. **Selbstversuche** (`goals.Experiment`):
   - Was man ausprobiert (verschlüsselt), bis zu vier Werte, Beginn und Dauer (7–90 Tage), verglichen mit ebenso vielen Tagen davor (A-B-Vergleich).
   - Je Wert: Mittel vorher und während, Hedges’ g und Welch-Test mit effektiver Zahl der Tage (Autokorrelation erster Ordnung).
   - Urteil:
     - „deutlich anders“ bei p < 0,05 und |g| ≥ 0,5;
     - „vielleicht“ bei p < 0,2 und |g| ≥ 0,3;
     - sonst „kein deutlicher Unterschied“;
     - „zu wenig Tage“, solange eine Phase weniger als 5 Tage hat.
   - Die Seite sagt, was ein solcher Vergleich nicht ausschließen kann: Erwartung, andere Veränderungen, Zufall.
   - Ein laufender Versuch erscheint in „Heute“. In der einfachen Ansicht ist er nicht verlinkt.
3. **Trainingsbelastung** auf der Seite „Trainings“, nach dem Banister-Modell:
   - Tageslast = Garmin-Trainingslast, sonst Trainingsminuten (je Tag die Quelle mit der meisten Last, damit verknüpfte Trainings nicht doppelt zählen);
   - Fitness = exponentielles Mittel über 42 Tage, Ermüdung über 7 Tage, Form = Fitness minus Ermüdung;
   - ein Satz zur Form und ein Verlauf über 90 Tage, gezeichnet auf dem Server.

## Alternativen

- **Selbstversuch mit Wechseln** (ABAB, randomisierte Tage): methodisch stärker, aber anspruchsvoller zu planen. Der Vergleich A-B ist der Einstieg; ABAB kann folgen.
- **Bayes-Auswertung:** Sie wäre besser zu deuten, braucht aber Annahmen über Vorwissen. Vorerst nicht.

## Konsequenzen

- Schwellen und Methode sind dokumentiert und getestet. Ein Selbstversuch bleibt ein Hinweis, kein Beweis.
