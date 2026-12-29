# ADR-0020: Analyseseite mit täglichen Zusammenhängen, eigenem Vergleich und fundierten Rezepten

- Status: Angenommen (2026-12-02, Ben: „Auf der Analyseseite hätte ich gerne die tagesaktuellen Zusammenhänge direkt (auch visuell in geeigneter Form) präsentiert …“)
- Datum: 2026-12-02
- Baut auf: [ADR-0017](0017-analyse-engine.md) (Analyse-Engine), [ADR-0019](0019-diagramme-ohne-bibliothek.md) (Diagramme ohne Bibliothek)

## Kontext

Bisher zeigte die Analyseseite nur Rezepte und Aufträge. Zusammenhänge sah man erst, wenn man selbst eine Entdeckung beauftragt hatte. Ben wünscht:

1. die aktuellen Zusammenhänge direkt auf der Seite, auch als Bild;
2. eigene Werte wählen und gemeinsam in einem Diagramm sehen;
3. die Rezepte behalten, aber platzsparend;
4. nur wissenschaftlich fundierte Methoden aus dem Fachgebiet, jeweils mit kurzer Info und Links auf die Studien.

## Entscheidung

1. **Tägliche Entdeckung:** Beim ersten Aufruf der Seite an einem Tag bestellt kindly selbst eine Entdeckung mit den Standardwerten (`requested_by = auto`). Sie zählt nicht als Auftrag der Person und erscheint nicht in deren Liste. Nach jeder fertigen Entdeckung werden die älteren gelöscht. Bis die neue fertig ist, zeigt die Seite die letzte.
   - Auslöser ist der Seitenaufruf, kein Zeitplan im Worker. Grund: Der Worker darf über Personen hinweg nur wartende Aufträge sehen (Row-Level Security). Ein Zeitplan bräuchte also eine neue, breitere Rechteregel. So läuft die Rechnung auch nur für Menschen, die die Seite nutzen.
2. **Karten mit Punktdiagramm:** Die sechs stärksten Zusammenhänge aus der Hauptliste (stabil, nicht erwartbar, mindestens mäßig, je Paar einer) stehen als Karten auf der Seite. Jede Karte zeigt:
   - den Satz in Alltagssprache und die Stärke;
   - ein Punktdiagramm: Mittelwert des zweiten Werts an den Tagen mit niedrigem, mittlerem und hohem erstem Wert (je ein Drittel der Tage), der Strich zeigt die mittlere Hälfte der Tage;
   - farblich hinterlegt das Drittel, in dem dein **letzter** Wert liegt. Das ist der tagesaktuelle Bezug: Er beschreibt, sagt aber nichts voraus.

   Warum Drittel statt Streudiagramm: Mittelwerte von Gruppen in der Einheit des Werts sind für Laien leichter zu lesen als Punktwolken. Punkte statt Balken, weil Balken bei Null beginnen müssten. Die Mittelwerte sind nicht bereinigt. Zeigen sie in eine andere Richtung als der bereinigte Zusammenhang, entfällt das Bild, weil es sonst in die Irre führt.
3. **Werte selbst vergleichen:** bis zu vier Werte aus den Merkmalen der Analyse, gewählt über die Adresse (`?f=…`). Dadurch funktioniert die Seite ohne JavaScript, und jede Karte kann direkt auf ihren Vergleich verlinken. Es gibt zwei Ansichten, **nie zwei y-Achsen**:
   - **Eine Skala:** jeder Wert als Abweichung von seinem Mittel im Zeitraum, in Standardabweichungen;
   - **Untereinander:** je ein Diagramm mit eigener Einheit und gemeinsamer Zeitachse.

   Die echten Werte zeigt der Tooltip. Farben: die Kategorie-Plätze 1 bis 4 der dataviz-Palette, geprüft für hell und dunkel. Im hellen Modus liegt der Kontrast von Orange, Türkis und Gelb unter 3:1. Deshalb benennen die Chips über dem Diagramm jede Linie als Legende, und der Tooltip nennt jeden Wert. Bei zwei Werten führt ein Link zum Rezept „Hängt Y mit X zusammen?“ mit beiden Werten vorausgefüllt.
   - Dafür darf der Web-Prozess die Merkmalstabelle `feature_value` lesen (nur lesen, Row-Level Security wie bisher).
4. **Rezepte kompakt:** eine Zeile mit Namen und Info-Knopf. Die Info ist ein Popover (HTML-Attribut `popover`, ohne Bibliothek) mit Beschreibung, Methode und Studienlinks. Die Aufträge stehen eingeklappt darunter.
5. **Nur fundierte Methoden** (die Studienlinks sind geprüft, die DOIs lösen auf):

   | Rezept | Methode | Studien |
   |---|---|---|
   | Zusammenhänge entdecken | Zeitreihen-Regression je Person mit Trend und Wochentag, Newey-West-Fehler, Benjamini-Hochberg, Halbierungsprobe | Jones & Kelly 2018; Fisher et al. 2018; Benjamini & Hochberg 1995; Newey & West 1987 |
   | Hängt Y mit X zusammen? | Regression mit Zeitverzug (N-of-1) | Daza 2018; Newey & West 1987 |
   | Y an Tagen mit und ohne X | Vergleich zweier Bedingungen wie in N-of-1-Studien, aber beobachtend | Kravitz, Duan et al. 2014 (AHRQ); Daza 2018 |
   | **neu:** HRV im Vergleich zu deinem Normalbereich | ln(RMSSD) als 7-Tage-Mittel gegen das Mittel der 21 bis 90 Tage davor ± 0,5 Standardabweichungen (kleinste bedeutsame Veränderung) | Plews et al. 2012, 2013; Buchheit 2014 |
   | **neu:** Schlafregelmäßigkeit | Sleep Regularity Index, minutengenau; ein Tag reicht von 12 Uhr bis 12 Uhr, nur Paare aufeinanderfolgender erfasster Tage | Phillips et al. 2017; Windred et al. 2024 |

   Bewusst nicht aufgenommen: die Acute:Chronic Workload Ratio (in der Fachliteratur umstritten) und Vergleiche mit Bevölkerungswerten (das wäre eine Bewertung).
6. **Gemeinsame Diagramm-Hilfen:** `static/js/chartkit.js` bündelt Achsen, Linien, Mittel und Tooltip für „Meine Werte“ und die Analyseseite.

## Was wir dafür aufgeben

- Wer die Seite nicht öffnet, bekommt keine neuen Zusammenhänge berechnet. Für die Startseite oder Benachrichtigungen bräuchte es später doch einen Zeitplan.
- Die erste Berechnung dauert bei vielen Daten rund eine Minute. Die Seite lädt sich dann nicht selbst neu, damit die Auswahl im Vergleich erhalten bleibt.
- Die Merkmale im Vergleich sind so aktuell wie die letzte Berechnung, also höchstens einen Tag alt. Für ganz frische Einzelwerte bleibt „Meine Werte“.
- Die Skala „Eine Skala“ braucht eine kurze Erklärung, dafür vermeidet sie die irreführende Doppelachse.
