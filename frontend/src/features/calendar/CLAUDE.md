# Kalender (`features/calendar`)

Die Seite `/calendar/` (ADR-0045): die Form einer Woche, als Liste, Wochenraster oder ein Tag. Die Adresse sagt, was gezeigt wird: `?view=day|week|list`, `?w=<Wochen ab jetzt>`, `?d=<Tag>`. Die zuletzt gewählte Ansicht merkt sich das Gerät (`app/storage.ts`: nur die Ansicht, nie Einträge).

## Dateien

- `api.ts`: `GET /api/v1/calendar?w=|d=`, `POST /calendar`, `PUT /calendar/{uid}`, `POST /calendar/{uid}/move`, `POST /calendar/{uid}/{accept|decline|done|skipped|delete}` (Server: `src/planner/api.py`; Logik: `src/planner/views.py`: `week_data`, `act`).
- `CalendarPage.tsx`: Seite mit Kopf, Navigation, Formular, Liste. `WeekGrid.tsx`: Raster (Woche oder ein Tag) mit Klick auf freie Zeit und Ziehen mit der Maus. `DayItem.tsx`: ein Eintrag der Liste. `EntryForm.tsx`: Formular. `LoadRules.tsx`, `loadMessages.ts`, `calendar.css`: „Zählt nicht als Belastung“, Titelanfänge täglicher Routinen (`GET`/`POST /api/v1/calendar/load-rules`, Server: `src/planner/routines.py`).

## Regeln

- **Der Server legt fest, was in der Woche steht**: eigene Einträge, geplante Aktivitäten („Antrieb und Stimmung“), Termine verbundener Kalender (nur lesen). Was ein Eintrag ist (`meta`) und in welcher Spur er neben überlappenden liegt (`lane`, `lanes`), kommt fertig.
- Nur eigene Einträge (`uid`) lassen sich ändern; Vorschläge erst nach dem Annehmen (`editable`).
- **Ziehen ist eine Abkürzung für die Maus**, in Viertelstunden; alles geht auch über das Formular (Tastatur, Touch). Der Server prüft das Verschieben (nicht über Mitternacht).
- Positionen im Raster setzt React über das CSSOM (keine Inline-Stile im HTML, CSP); die Höhe einer Stunde kommt aus dem Stylesheet (`--cal-hour`).
- Titel und Notizen sind verschlüsselte Daten der Person: nie in den Speicher des Browsers.

## Prüfen

```
cd frontend && npx vitest run src/features/calendar
```
