# Ziele und Selbstversuche (`features/goals`)

Zwei Seiten in zwei Rahmen (ADR-0055, ADR-0119):

- **Ziele** `/goals/` (unter „Plan“, Rahmen `goals`): ein Zielwert je Wert; laufende Selbstversuche stehen markiert dabei.
- **Selbstversuche** `/goals/experiments/` (unter „Auswertungen“, Rahmen `experiments`): eine Veränderung für einige Tage, verglichen mit den Tagen davor. `?preset=<key>` füllt das Formular mit einer Vorlage (ADR-0062); `#exp-<uid>` und `#new-experiment` springen an die Stelle.

## Dateien

- `api.ts`: `GET`/`POST /api/v1/goals`, `DELETE /goals/{id}`, `GET`/`POST /goals/experiments`, `DELETE /goals/experiments/{uid}` (Server: `src/goals/api.py`; Logik: `src/goals/views.py`, Rechnung: `src/goals/service.py`).
- `GoalsPage.tsx`, `TrialsPage.tsx`, `NewTrial.tsx` (Formular mit Vorlagen), `parts.tsx` (gemeinsame Teile), `messages.ts`.

## Regeln

- **Ein Ziel hat keinen Anteil des Wegs und kein Urteil** (ADR-0110): Stand, Trend und „bis zum gewählten Tag braucht das …“ kommen als fertige Sätze vom Server. Die App rechnet nichts.
- **Das Ergebnis eines Selbstversuchs** („deutlich anders“, „noch zu wenige Tage“) kommt vom Server; der Absatz zur Methode sagt, was der Vergleich nicht ausschließen kann, und bleibt stehen.
- Höchstens vier Werte je Selbstversuch; der Server prüft und sagt es.
- Zwischen den beiden Seiten wird geladen (zwei Rahmen): gewöhnliche Links, kein `Link`.
- Titel und Beschreibung eines Selbstversuchs sind verschlüsselte Notizen der Person: nie in den Speicher des Browsers.

## Prüfen

```
cd frontend && npx vitest run src/features/goals
```
