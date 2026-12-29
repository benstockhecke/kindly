# Heute auf einen Blick (`features/focus`)

Die Seite `/focus/` (Zielgruppen Z6, ADR-0128): der Tag, die Medikamente von heute, die letzten zwei Wochen nebeneinander. Nur Anzeige.

- `api.ts`: `GET /api/v1/focus` (Server: `src/focus/api.py`; Logik: `src/focus/views.py`: `glance`; Rechnung: `src/focus/service.py`).
- `FocusPage.tsx`: die Seite.

## Regeln

- **Kurz, wenige Schritte.** Keine weiteren Abschnitte ohne Not.
- **Keine Bewertung eines Medikaments:** Werte stehen nebeneinander; die Sätze „ohne Bewertung“ und „keine Bewertung des Medikaments“ bleiben. Der Vergleich mit/ohne Einnahme ist ein medizinischer Teil und kommt nur, wenn der Server ihn liefert.
- Alle Zahlen und Zeiten kommen fertig formatiert vom Server.

## Prüfen

```
cd frontend && npx vitest run src/features/focus
```
