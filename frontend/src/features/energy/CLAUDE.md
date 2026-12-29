# Energie und Belastung (`features/energy`)

Die Seite `/energy/` (Zielgruppen Z7, ADR-0129): Kräfte einteilen bei wenig Energie.

- `api.ts`: `GET /api/v1/energy`, `POST /energy` (ein Tippen: Energie jetzt), `PUT /energy/limit` (Server: `src/energy/api.py`; Logik: `src/energy/views.py`: `pacing`, `act`).
- `EnergyPage.tsx`: die Seite.

## Regeln

- **Ein Tippen reicht, nichts ist Pflicht:** fünf große Knöpfe, kein Formular, keine Rückfrage. Der Wert landet im Tagebuch.
- **Beschrieben, wie es war, keine Vorhersage.** Der Hinweis nach einem Tag großer Belastung kommt nur, wenn der Server ihn setzt (medizinischer Teil), und bleibt vorsichtig formuliert („vielleicht“).
- **kindly schlägt keine Pulsgrenze vor.** Die Spalte „Minuten über …“ erscheint nur mit einer eigenen Grenze.

## Prüfen

```
cd frontend && npx vitest run src/features/energy
```
