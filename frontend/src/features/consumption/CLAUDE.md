# Getränke und Rauchfrei (`features/consumption`)

Zwei Seiten in zwei Rahmen: das Getränke-Tagebuch `/consumption/alcohol/` (`?d=<Tag>`; Zielgruppen Z2, ADR-0124) und „Rauchfrei“ `/consumption/smokefree/` (Z8, ADR-0130).

- `api.ts`: `GET`/`PUT /api/v1/consumption/alcohol`, `GET`/`POST /consumption/smokefree`, `PUT /consumption/smokefree/stop` (Server: `src/consumption/api.py`; Logik: `src/consumption/views.py`).
- `DrinksPage.tsx`, `SmokefreePage.tsx`.

## Regeln

- **Ruhig und ohne Moral:** keine Bewertung, keine Serien, kein Zähler rauchfreier oder trockener Tage, keine Farben für „gut“ oder „schlecht“.
- **Der Hinweis auf Beratungsstellen** erscheint nur, wenn der Server ihn setzt (`heavy`), und urteilt nicht.
- Werte und Verläufe („58/min seitdem, 62/min in den vier Wochen davor“) kommen als fertige Sätze vom Server; „ohne Bewertung“ steht dabei.
- Ein Tippen reicht für das Verlangen; alles andere ist freiwillig.

## Prüfen

```
cd frontend && npx vitest run src/features/consumption
```
