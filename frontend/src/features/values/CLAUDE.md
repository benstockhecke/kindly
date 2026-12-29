# Meine Werte (`features/values`)

Die Übersicht `/values/`: je Wert eine Kachel mit Zahl, Bewertung in Worten, kleiner Kurve und Herkunft; oben „Auf einen Blick“, darunter nach Bereichen. Zeitraum der Kurven, Bereich und Suche grenzen ein.

Dazu die Seite eines Werts `/values/value/<Code>/` (eigener Rahmen `value`): Zusammenfassung, großes Diagramm, alle Tage als Tabelle.

## Dateien

- `ValuePage.tsx`: die Seite eines Werts (`GET /api/v1/health/values/{code}`; Daten: `views.value_history`). Das große Diagramm mit der Achsen-Einstellung zeichnet weiter `static/js/values.js` (`window.kindlyValueChart`) in das Markup der Seite; die Hülle lädt es (`spa.shell(value_chart=True)`). `Mark.tsx`: Herkunft eines Werts.

- `api.ts`: `GET /api/v1/health/values` (Server: `src/health/api.py`; Daten: `src/health/views.py`: `overview`).
- `ValuesPage.tsx`: Seite mit Filtern. `Tile.tsx`: eine Kachel. `spark.ts`: Geometrie der Kurve und was ohne Bewertung unter der Zahl steht (rein, getestet). `Example.tsx`: Beispielbild für die leere Seite.

## Regeln

- **Die Bewertung kommt vom Server** (`health.assess`, ADR-0071) und hat immer Vorrang. Nur ohne sie schreibt die App eine nüchterne Zeile aus dem Zeitraum („3 Tage mit Wert“, „etwa wie sonst“ bei eigenen Einschätzungen, ADR-0060); keine Schwellen, keine Farben.
- **Die Reihen bleiben im Arbeitsspeicher.** Gemerkt wird nur der gewählte Zeitraum (`app/storage.ts`), kein Wert.
- Laborwerte (`sparse`) bekommen Punkte, keine Linie über Monate; Ereignisse (`events`) einen Punkt je Tag.
- Die Kachel führt auf die Seite des Werts (anderer Rahmen: die Seite lädt ganz).

## Prüfen

```
cd frontend && npx vitest run src/features/values
```
