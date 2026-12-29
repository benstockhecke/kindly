# ADR-0045: Bereich „Psyche“ und Kalender für die Wochenstruktur

- Status: Angenommen
- Datum: 2026-12-04
- Baut auf: [ADR-0041](0041-psychische-gesundheit-tagebuch-themen.md), [ADR-0042](0042-themen-anspannung-antrieb-krisenplan.md)

## Kontext

Laut Ben gehören Skills und Krisenplan thematisch nicht ins Tagebuch:
- **Psyche:** Es soll einen allgemeinen Menüpunkt für das Seelische geben, und Werkzeuge gehören zu ihrem Thema.
- **Kalender:** Oben soll ein Punkt „Kalender“ bleiben, der auf eine eigene Seite führt. Er ist für die Wochenstruktur gedacht: Später sollen Therapie oder KI-Assistent dort Vorschläge machen. Um Tageswerte geht es dabei nicht.

## Entscheidung

1. **Hauptmenü:** Meine Werte · Psyche · Kalender · Dokumente · Analysen · Manuelle Eingaben. „Meine Werte“ bleibt, weil dort auch die Werte der Psyche erscheinen.
2. **„Psyche“** (`/mind/`) mit zwei Leisten:
   - **Oben:**
     - Übersicht · Tagebuch · ein Reiter je eingeschaltetem Thema · Themen;
     - rechts, ruhig hervorgehoben, „Krisenplan“.
   - **Darunter** die Seiten des gewählten Bereichs:
     - Tagebuch: Heute · Verlauf · Wochenkarte;
     - Anspannung und Gefühle: Meine Skills · Atemübung;
     - Antrieb und Stimmung: Aktivitäten.
   - **Übersicht:** „Wie geht es dir gerade?“, „Diese Woche“ (Tage mit Einträgen, Stimmung, Skills, Aktivitäten), die Themen mit ihren Seiten, Hilfe-Hinweis.
   - **Krisenplan:** außerhalb der Themen, weil er auch ohne Thema gilt; zusätzlich im Profilmenü.
   - **Erfassen** bleibt an einer Stelle: Die Fragen der Themen erscheinen im Tagebuch. In den Themen stehen die Werkzeuge.
   - **Technik:** Jedes Thema nennt seine Seiten selbst (`Topic.pages`); ein neues Thema bringt seine Reiter mit.
   - **Alte Adressen:** `/diary/…` leitet weiter.
   - **Umbenennung:** Der Monatsblick des Tagebuchs heißt jetzt „Verlauf“, damit er nicht mit dem Kalender verwechselt wird.
3. **Kalender** (`/calendar/`, App `planner`): die Woche als sieben Spalten.
   - **Einträge:** Termin, Aktivität, Routine, Pause oder Sonstiges. Dazu optional Uhrzeit von–bis, Notiz, „jede Woche an diesem Wochentag“ und erledigt.
   - **Aktivitäten** des Themas „Antrieb und Stimmung“ erscheinen mit; bewertet werden sie auf ihrer Seite.
   - **Titel und Notizen** sind Freitext und deshalb verschlüsselt.
   - **Vorbereitet für Vorschläge:**
     - Ein Eintrag hat eine Herkunft (selbst, Therapie, Assistent), das Pseudonym der vorschlagenden Fachperson und den Status „vorgeschlagen“.
     - Die Person nimmt einen Vorschlag an oder lehnt ihn ab; erst dann gehört er zum Plan.
     - Wer Vorschläge einträgt (Fachkonto mit Freigabe, Assistent), regelt ein späterer Schritt mit eigener Datenbankregel.

## Konsequenzen

- **Aktivitäten** des Themas und Kalendereinträge sind noch getrennt gespeichert. Sie zusammenzuführen ist ein späterer Schritt, wenn Vorschläge auch Aktivitäten betreffen.
- Der Datenexport enthält den Kalender im Klartext.

## Nachtrag: Zeitraster wie in einer Kalender-App

Auf Bens Wunsch (Vorbild: Outlook) hat der Kalender drei Ansichten: Tag · Woche · Liste. Die zuletzt gewählte bleibt.

- **Tag und Woche** als Zeitraster:
  - Stunden als Zeilen (mindestens 6–22 Uhr, bei früheren oder späteren Einträgen mehr);
  - Einträge als Blöcke in der Länge ihrer Dauer (ohne Ende 30 Minuten);
  - überlappende Einträge nebeneinander;
  - Einträge ohne Uhrzeit in der Zeile „Ganztägig“;
  - die aktuelle Uhrzeit als Linie; das Raster scrollt zu ihr.
- **Tagesansicht:** dazu eine Leiste mit den Tagen der Woche und darunter die Einträge des Tages mit Abhaken, Löschen, Annehmen und Ablehnen.
- **Technik:** Die Lage der Blöcke berechnet der Server; ein kleines Skript setzt sie über das CSSOM, weil die Seite keine Inline-Styles hat (CSP).
