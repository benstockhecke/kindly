# ADR-0028: Anregungen aus intervals.icu, kritisch übernommen

- Status: Angenommen
- Datum: 2026-12-03

## Kontext

Grundlage war eine Durchsicht von intervals.icu, nur lesend; es wurden keine Daten übernommen. Ziel war nicht, intervals.icu nachzubauen, sondern Anregungen zu finden und sie auf Nutzen und Bedienbarkeit für kindly zu prüfen. Grundlage waren außerdem öffentliche Quellen (Forum, Funktionsseiten).

### Beobachtungen zur Bedienung

Gut:
- Der **Kalender** zeigt je Tag kompakt Schlaf, Ruhepuls, HRV und Schritte. Daneben steht eine Wochenspalte mit Summen.
- Ein **„Anpassen“-Seitenpanel** je Ansicht lässt sich anheften.
- Unter dem Fitness-Diagramm stehen **Erklärtexte mit Quellen**.
- **Schnellwahlen für Zeiträume** sind in der Kopfzeile (7 Tage, 1 Monat, 42 Tage …).
- **Hover zeigt alle Werte** des Tages.

Schwach:
- **Sehr dichte Oberfläche** mit Abkürzungen ohne Erklärung (Q2, HFRC, W', eFTP) und Symbolen ohne Text.
- Bedeutung steckt **nur in Farben**, etwa die farbige Schlafqualität.
- Die **Einstellungsseite** ist eine einzige sehr lange Seite: Sport, Zonen, Datenschutz, Saisons, Wellness, gut 25 Benachrichtigungs-Schalter, Merchandise.
- Ein **Spendenhinweis als Dialog** erscheint beim Öffnen.
- Leere Seiten haben **keine Hilfe zum Einstieg** („Keine Aktivitäten gefunden“).
- Das Fitness-Diagramm ist bei **wenig Training kaum lesbar** (Achse 0–8), ohne Hinweis darauf.
- **Saisons** (benannte Zeiträume) gibt es zwar, im angesehenen Konto waren aber keine angelegt. Selbst anzulegende Strukturen werden offenbar selten genutzt.

Daraus folgt für kindly: keine Abkürzungen, Bedeutung nie nur über Farbe, kurze Einstellungen am Ort ihrer Wirkung, Erklärungen mit Quellen beibehalten. Was kindly aus den Daten selbst ableiten kann, soll es anbieten, statt die Person anlegen zu lassen.

## Entscheidung

Aus sechs Ideen werden fünf umgesetzt, jede umgebaut. Eine wird verworfen.

1. **Normalbereiche für mehrere Werte** (statt nur HRV). Gilt für nächtliche HRV, Ruhepuls, Schlafdauer und AHI.
   - Verglichen wird das 7-Tage-Mittel mit dem Mittel der 60 Tage davor ± 0,5 SD ([Plews u. a. 2012](https://doi.org/10.1007/s00421-012-2354-4), [Norman u. a. 2003](https://doi.org/10.1097/01.MLR.0000062554.74615.4C)).
   - *Hinterfragt:* Die Idee „ein Tag außerhalb ist ein akutes Signal“ wurde verworfen. Ein Band von ±0,5 SD verlässt man an mehr als der Hälfte aller normalen Tage.
   - Einzelne Tage werden deshalb nur im Diagramm markiert, und zwar erst ab 2,5 SD Abstand (bei normal verteilten Werten etwa 1 % der Tage; 2 SD markierten in Testdaten zu viele Tage). Gewertet wird nur das 7-Tage-Mittel.
   - Die bisherige tägliche HRV-Analyse geht darin auf. Ältere HRV-Ergebnisse bleiben lesbar.
2. **Hinweis bei mehreren Werten zugleich.** Liegen mindestens zwei Werte gleichzeitig auf ihrer ungünstigen Seite, kommt ein ruhiger Hinweis. Ungünstig heißt: HRV niedrig, Ruhepuls hoch, Schlaf kurz, AHI hoch.
   - *Hinterfragt:* Wearable-Studien zeigen Veränderungen von Ruhepuls und Schlaf vor Infekten ([Radin u. a. 2020](https://doi.org/10.1016/S2589-7500(19)30222-5), [Mishra u. a. 2020](https://doi.org/10.1038/s41551-020-00640-6)). Fehlalarme sind dort aber häufig.
   - Darum keine Warnfarbe und keine Benachrichtigung. Der Text nennt die häufigen Anlässe und sagt ausdrücklich, dass kindly den Grund nicht erkennen kann.
3. **Ein Tag über alle Diagramme einer Seite.** Zeigt man im einen Diagramm auf einen Tag, erscheint derselbe Tag in den anderen. Ein Klick hält ihn mit Datumsmarke fest, ein zweiter Klick oder Esc löst ihn.
   - *Hinterfragt:* Bei verglichenen Zeiträumen meint „Tag 12“ in jedem Zeitraum ein anderes Datum. Dort gibt es deshalb keine gemeinsame Markierung.
4. **Benannte Zeiträume.**
   - Im Tab „Erkunden“: das aktuelle Zeitfenster unter einem Namen merken, wieder anspringen und damit vergleichen. Die Auswahl „Vergleichen mit“ ersetzt den Haken „ein Jahr früher“.
   - Auf Arbeitsflächen sind sie als Zeitraum wählbar.
   - *Hinterfragt:* Weil selbst angelegte Zeiträume selten gepflegt werden (siehe Saisons), schlägt kindly die wichtigsten aus den Daten vor: **„Vor der CPAP-Therapie“** und **„Mit CPAP-Therapie“**, ab dem ersten Tag mit CPAP-Daten.
   - Auf Arbeitsflächen wird der Zeitraum mit Namen kopiert. Spätere Änderungen am benannten Zeitraum wirken dort nicht nach; das ist einfacher und vorhersehbar.
5. **Tabellen je Monat oder Woche.**
   - Wahlweise Summen für Werte, die sich addieren: Schritte, Kalorien, Minuten, Strecke.
   - Dazu die Veränderung gegenüber dem Monat oder der Woche davor. Angebrochene Zeilen sagen, auf wie vielen Tagen sie beruhen.
   - *Hinterfragt:* intervals.icu lässt die Rechenart je Spalte wählen und färbt Änderungen nach Vorzeichen. kindly entscheidet selbst, welche Werte sich addieren lassen. Änderungen bekommen Pfeile und keine Farbe, weil „höher“ je nach Wert gut oder schlecht ist (Ruhepuls oder HRV).
   - Voreingestellt bleibt der Mittelwert je Tag: Eine Summe über eine Woche mit Lücken sieht kleiner aus, als sie war.
6. **Verworfen: frei berechnete Werte (Formeln).**
   - Ein Formeleditor passt nicht zu Menschen ohne Programmierkenntnisse und erzeugt leicht irreführende Werte.
   - kindly hat bereits kuratierte abgeleitete Werte: Trainingsbelastung über 7 Tage, Schlafunregelmäßigkeit, CPAP-Anteil, Stress im Wachzustand.
   - Die Analysen rechnen intern schon dort mit dem Logarithmus, wo es statistisch nötig ist (HRV). Rangbasierte Verfahren wie der Trendtest brauchen ihn nicht.
   - Ein neuer abgeleiteter Wert kommt künftig als kuratierter Wert mit Begründung.

Ebenfalls nicht übernommen:
- Fitness/Ermüdung/Form als Mittelpunkt; das ist trainingsspezifisch.
- Selbst geschriebene Diagramm-Skripte; ein Sicherheitsrisiko.
- Eigene Felder zum Selbst-Eintragen; abgelehnt mit ADR-0018.

## Konsequenzen

- Neue Tabelle `analysis_named_period` (Row-Level Security, im Export).
- Die tägliche Analyse „Normalbereiche“ ersetzt „HRV im Vergleich zum Normalbereich“. Das Widget „HRV“ wird zum Widget „Normalbereich“ mit Wertauswahl; sein interner Schlüssel bleibt, damit gespeicherte Startseiten weiter gelten.
- **Monatskalender** (nachträglich auf Bens Wunsch, unter „Meine Werte“): je Tag bis zu sechs gewählte Werte, rechts je Woche das Mittel je Tag.
  - Anders als bei intervals.icu steht in jeder Zelle der Name des Werts statt einer Abkürzung, und es gibt keine Farben: Ob ein Wert gut oder schlecht ist, hängt vom Wert ab, und Farben allein sind nicht barrierefrei.
  - Die Woche zeigt das Mittel je Tag, auch für Schritte: Eine Wochensumme neben Tageswerten verleitet zu falschen Vergleichen, und angebrochene Wochen wären sonst kleiner. Auf wie vielen Tagen das Mittel beruht, steht dabei.
  - Schlafdauer als Stunden und Minuten (6:04 h statt 6,07 h).
  - Die Auswahl der Werte steht im Konto (`health_month_view`, mit RLS und im Export) und gilt so auf allen Geräten; ohne Auswahl die wichtigsten Werte, die es gibt. Laborwerte bleiben draußen (zu selten für eine Tagesansicht).
  - Ohne JavaScript; auf dem Handy wird aus dem Raster eine Liste der Tage.
