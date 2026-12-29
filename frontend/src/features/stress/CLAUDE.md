# Stress und kurze Übungen (`features/stress`)

Drei Seiten in einem Rahmen (`stress`, ADR-0066): „Mein Stress“ `/mind/stress/`, die Übungen `/mind/stress/exercises/` und eine Übung `/mind/stress/exercises/<key>/`.

## Dateien

- `api.ts`: `GET /api/v1/mind/stress`, `GET /mind/calm`, `GET`/`POST /mind/calm/{key}`; der Check-in ist ein Eintrag des Tagebuchs (`POST /mind/moment`). Server: `src/mind/api.py`; Logik: `src/mind/stress_views.py`, `src/mind/calm.py`.
- `Pages.tsx`: alle drei Seiten, der Zeitmesser. Regler und Atemkreis kommen aus `ui/`.

## Regeln

- **Was die letzten vier Wochen sagen** (erlebter und gemessener Stress, woher er kam, was hilft) kommt als fertige Sätze vom Server. „Was hilft“ zeigt, was der Person guttut, nicht, was allgemein wirkt: Der Satz dazu bleibt.
- **Der Zeitmesser ist leise:** kein Ton, kein Druck, jederzeit anzuhalten; „Ohne Speichern beenden“ ist gleichwertig mit „Fertig“.
- Der Hinweis „wenn eine Übung unruhiger macht: aufhören“ steht bei der Liste und bei jeder Übung und bleibt.
- Der Regler zählt nur, wenn er berührt wurde: Ohne Wert wird nichts gespeichert.

## Prüfen

```
cd frontend && npx vitest run src/features/stress
```
