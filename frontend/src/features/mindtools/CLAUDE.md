# Werkzeuge der Tagebuch-Themen (`features/mindtools`)

Vier Seiten (ADR-0041, ADR-0042):

- **Skillskoffer** `/mind/tension/skills/` und **Atemübung** `/mind/tension/breathe/` (Rahmen `skills`).
- **Krisenplan** `/mind/crisis/` (Rahmen `crisis`).
- **Aktivitäten** `/mind/activation/activities/` (Rahmen `activities`).

## Dateien

- `api.ts`: `GET /api/v1/mind/skills`, `POST /mind/skills`, `PUT /mind/skills/limits`, `POST /mind/skills/{key}/{action}`, `GET`/`PUT /mind/crisis`, `GET`/`POST /mind/activities`, `POST /mind/activities/{key}/{action}` (Server: `src/mind/api.py`; Logik: `src/mind/views.py`).
- `SkillsPage.tsx`, `BreathePage.tsx`, `CrisisPage.tsx`, `ActivitiesPage.tsx`, `State.tsx`.

## Regeln

- **Krisenplan:** Die Notfallnummern stehen ganz oben und brauchen keine Daten: Sie sind auch da, wenn sonst nichts lädt. Der Satz „wird niemandem geschickt, löst keinen Alarm aus“ bleibt. Der Plan ist verschlüsselt und kommt nie in den Speicher des Browsers.
- **Skillskoffer:** Was die Erfahrung sagt („3-mal genutzt · 2-mal deutlich geholfen“) und was daraus vorgeschlagen wird, kommt vom Server. Der Warnhinweis (`caution`) steht bei jedem Skill, für den er gilt. „Ersetzt kein Skills-Training“ bleibt.
- **Atemübung:** startet nie von selbst und lässt sich jederzeit anhalten (WCAG 2.2.2); die Bewegung macht das Stylesheet, bei „Bewegung reduzieren“ wechseln nur die Worte.
- **Aktivitäten:** „Hat nicht geklappt“ ist gleichwertig mit „Fertig“; nichts wird gezählt oder bewertet (ADR-0110).

## Prüfen

```
cd frontend && npx vitest run src/features/mindtools
```
