# Schichtplan (`features/shifts`)

Die Seite `/shifts/` (Zielgruppen Z9, ADR-0131): eine Schicht je Tag für drei Wochen ab diesem Montag.

- `api.ts`: `GET /api/v1/shifts`, `PUT /shifts` (die gezeigten Tage), `POST /shifts/rotation` (Server: `src/shifts/api.py`; Logik: `src/shifts/views.py`: `plan`, `act`).
- `ShiftsPage.tsx`: die Seite.

## Regeln

- Eine Schicht **aus dem Kalender** der Person ist vorausgewählt und als solche markiert; erst Speichern macht sie zur eigenen.
- Den Rhythmus (F, S, N, -) prüft der Server und sagt, wenn er ihn nicht lesen kann.
- Schlaf und Sonnenschein je Schichtart kommen fertig formatiert; es sind Mittelwerte, keine Bewertung.

## Prüfen

```
cd frontend && npx vitest run src/features/shifts
```
