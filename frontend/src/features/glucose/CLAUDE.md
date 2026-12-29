# Glukoseverlauf (`features/glucose`)

Die Seite `/glucose/` (Zielgruppen Z11, ADR-0133).

## Dateien

- `api.ts`: `GET /api/v1/glucose`, `PUT /glucose/range` (Server: `src/glucose/api.py`; Logik: `src/glucose/views.py`: `course`, `save_target`).
- `GlucosePage.tsx`: Tabelle der letzten zwei Wochen und der eigene Zielbereich.

## Regeln

- **Nur Anzeige eigener Werte:** keine Hinweise zu Insulin oder Korrekturen, keine Warnungen, keine Vorhersagen, keine Farben für „gut“ oder „schlecht“. Der Satz dazu steht oben und bleibt.
- **kindly schlägt keinen Zielbereich vor;** es zählt nur den Anteil der Werte im Bereich der Person. Die Spalte erscheint nur, wenn ein Bereich gesetzt ist.
- Alle Zahlen kommen fertig formatiert vom Server; Spalten ohne einen einzigen Wert lässt er weg (`shown`).

## Prüfen

```
cd frontend && npx vitest run src/features/glucose
```
