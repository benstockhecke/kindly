# ADR-0086: Themen und Funktionen; offene Punkte der Usability-Prüfung

- Status: Angenommen
- Datum: 2026-12-07
- Ergänzt: [ADR-0084](0084-usability-pruefung.md)

## Kontext

ADR-0084 ließ sechs Punkte offen. Ben: „Setze alles um wie von Dir empfohlen.“

## Entscheidung

### Begriffe: Themen und Funktionen

Für Nutzer standen „Paket“, „Thema“ und „Baustein“ nebeneinander, obwohl ein „Thema“ unter „Meine Themen“ schon immer ein Paket war. Jetzt gilt in der Oberfläche:
- **Thema** (bisher Paket): eine Lebenslage, etwa Wechseljahre, Schlafprobleme oder Stress. Man wählt Themen.
- **Funktion** (bisher Baustein): ein Teil von kindly, etwa Tagebuch, Medikamente oder Mitbringbogen. Ein Thema bringt seine Funktionen mit, einzelne lassen sich an- und ausschalten.
- Die Seite heißt „Themen und Funktionen“.

Umgesetzt ist das in 44 deutschen Texten. Im Code bleiben `Package` und `Module`; eine Umbenennung dort hätte keinen Nutzen für Nutzer und viel Risiko. Die Datenpakete des Assistenten (Alltag, Gesundheit, Besonders schützenswert) sind kein Thema und werden nur mit ihren Namen gezeigt.

### Eingaben bleiben nach Fehlern erhalten

Viele Formulare antworten mit Weiterleitung und Meldung, dabei ging die Eingabe verloren. Statt rund 40 Ansichten einzeln umzubauen, gilt jetzt eine allgemeine Lösung (`static/js/keep.js`):
- Vor dem Absenden legt der Browser die Felder in den Speicher dieses Tabs (`sessionStorage`).
- Zeigt die nächste Seite eine Fehlermeldung, wird dasselbe Formular wieder gefüllt, aufgeklappt, rot umrandet und fokussiert.
- Ohne Fehler wird die Kopie sofort gelöscht, spätestens nach 2 Minuten.
- **Nie** gespeichert werden Passwortfelder (ganze Formulare mit Passwort fallen weg), Dateien und versteckte Felder.
- Die Daten verlassen den Browser nicht. Auf dem Server, etwa in der Sitzung in der Identitäts-Datenbank, landen keine Gesundheitswerte.

Offen bleibt die Fehlermeldung direkt am Feld. Dafür müsste jede Ansicht ihre Formulare neu darstellen.

### Startseite auf dem Handy

- **Fehler behoben:** Auf dem Handy behielt das Raster die Zeilenhöhen vom Tablet-Raster. Darunter blieben rund 1.000 px leer. Die Regel für das Handy war schwächer als die Regel außerhalb des Anordnens.
- **Leere Widgets:** Widgets, die nur einen Hinweis zeigen („Noch keine Daten …“), rücken auf dem Handy ans Ende und brauchen eine Zeile. Beim Anordnen gilt die gewählte Reihenfolge.
- Gemessen mit synthetischem Konto bei 390 px: von 4.850 auf 4.490 px. Den Rest machen Inhalte aus.

### Schlafdauer-Kachel

Geprüft bei 390, 834 und 1024 px: Der Wert ist bei allen Breiten gleich. Der Unterschied in der Prüfung kam von der Uhrzeit:
- Bevor die tägliche Auswertung gelaufen ist, zeigt die Kachel die letzte Nacht („Heute 6 h 35“).
- Danach zeigt sie das 7-Tage-Mittel mit der letzten Nacht darunter (Einordnung in `analysis/assess.py`, seit ADR-0098 `health/assess.py`).

Das ist gewollt, keine Änderung.

### Zyklus-Kalender

- Wochentagsköpfe (`th scope="col"`, ausgeschrieben in `abbr`) und eine unsichtbare Tabellenüberschrift.
- Jeder Tag nennt seinen Zustand in Worten für Screenreader: Periode, Schmierblutung, erwartet, mit Einträgen.
- Heute trägt `aria-current="date"`.
- Nicht mehr nur Farbe:
  - ● für die Periode, ○ für die Schmierblutung;
  - gestrichelter Rahmen für „erwartet“;
  - die Legende zeigt dieselben Zeichen.

### Ein Weg je Ziel

- „Dokumente“ steht nicht mehr unter „Mehr“, sondern nur noch unter Plan, als Reiter neben Kalender und Aufgaben.
- „Themen und Funktionen“ und „Datenquellen“:
  - auf dem Handy nur unter „Mehr“;
  - auf breiten Bildschirmen, wo es kein „Mehr“ gibt, im Profilmenü.
- Nebenbei behoben: Ohne Krisenplan-Funktion stand das Profilbild auf dem Handy links und sein Menü ragte aus dem Bild.

## Folgen

- Echte Nutzertests mit nicht technikaffinen Menschen bleiben nötig, auch für die neuen Begriffe.
- `keep.js` wirkt auf alle Formulare mit `method="post"`. Mit `data-no-keep` lässt es sich für ein Formular abschalten.
