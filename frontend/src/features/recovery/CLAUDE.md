# Mein Weg (`features/recovery`)

Zwei Seiten in einem Rahmen (`recovery`; Zielgruppen Z10, ADR-0132): `/recovery/` (kurzer Eintrag am Tag, die letzten zwei Wochen) und `/recovery/plan/` (Plan für riskante Momente).

- `api.ts`: `GET`/`POST /api/v1/recovery`, `GET`/`PUT /recovery/plan` (Server: `src/recovery/api.py`; Logik: `src/recovery/views.py`).
- `Pages.tsx`: beide Seiten.

## Regeln

- **Beschrieben, wie es war:** keine Vorhersage, keine Bewertung, kein Zähler; „ein Ausrutscher gehört zu vielen Wegen“ bleibt stehen.
- **Ein Tippen je Angabe** (Verlangen, konsumiert ja/nein); nichts ist Pflicht.
- **Der Plan** ist verschlüsselt und geht an niemanden: Der Satz dazu und die Notfallzeile (112, Hotline) stehen immer auf der Seite, auch wenn nichts lädt. Der Plan kommt nie in den Speicher des Browsers.

## Prüfen

```
cd frontend && npx vitest run src/features/recovery
```
