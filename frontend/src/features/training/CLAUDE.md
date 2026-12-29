# Trainings (`features/training`)

Die Seite `/values/trainings/`: Trainingsbelastung (Fitness, Ermüdung, Form nach Banister) und jedes Training mit seinen Werten je Quelle. Gleichzeitig aufgezeichnete Trainings mehrerer Quellen stehen zusammen (ADR-0016).

## Dateien

- `api.ts`: `GET /api/v1/health/trainings`, `POST …/trainings/join`, `POST …/trainings/separate` (Server: `src/health/api.py`, Daten: `src/health/trainings.py`).
- `TrainingsPage.tsx`: die Seite. `messages.ts`: Texte. „Korrigieren“: `ui/FixBox.tsx` (auch von den Nächten genutzt).

## Regeln

- **Der Satz zur Form** („Deutlich müde …“) ist eine Aussage des Produkts und kommt fertig vom Server. Die App legt keine Schwellen fest.
- **Die Kurve** von Fitness und Ermüdung zeichnet der Server als Punkte zweier Linien; die App setzt sie nur ein.
- Werte kommen roh und werden mit `app/format.ts` (`amount`) geschrieben.

## Prüfen

```
cd frontend && npx vitest run src/features/training
```
