# Monatskalender (`features/month`)

Die Seite `/values/month/` (ADR-0028): je Tag die gewählten Werte, je Woche ihr Mittel je Tag. Jeder Wert steht mit Namen in der Zelle, ohne Abkürzungen und ohne Farben. `?m=2026-11` öffnet einen Monat.

## Dateien

- `api.ts`: `GET /api/v1/health/month/{month}`, `PUT /api/v1/health/month-values` (Server: `src/health/api.py`; Daten: `src/health/views.py`: `month_calendar`, `choose_month_values`).
- `MonthPage.tsx`: Kalender, Blättern, Auswahl der Werte. `messages.ts`: Texte.

## Regeln

- **Die Zahlen in den Zellen schreibt der Server** (schmale Zellen: „6:04 h“, Minuten unter einer Stunde als Minuten). Die App rechnet keine Mittel.
- **Die Auswahl der Werte liegt im Konto**, nicht im Browser: Sie gilt auf jedem Gerät. Der Server kürzt auf die erlaubte Zahl und kennt nur echte Werte.
- Keine Farben für „gut“ oder „schlecht“: Der Kalender zeigt, er bewertet nicht.

## Prüfen

```
cd frontend && npx vitest run src/features/month
```
