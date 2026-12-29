# Mein Plan (`features/careplan`)

Die Seite `/plan/` (ADR-0051): kleine, regelmäßige Dinge, eigene oder von einer Fachperson vorgeschlagen. Die Person entscheidet, was sie übernimmt.

## Dateien

- `api.ts`: `GET /api/v1/careplan`, `POST /careplan` (neue Aufgabe), `POST /careplan/{uid}/{action}` (Server: `src/careplan/api.py`; Logik: `src/careplan/views.py`: `plan`, `act`; Regeln: `src/careplan/service.py`, `adapt.py`).
- `PlanPage.tsx`: Seite. `TaskRow.tsx`: was eine Aufgabe ist. `ActiveTask.tsx`: was man mit einer laufenden tun kann. `AddForms.tsx`, `TrainingForm.tsx`, `fields.tsx`: die vier Formulare.

## Regeln

- **Die Menge eines Trainingsplans passt nur der Server an** (Stufe C, ADR-0135/0136): „Diese Woche: 95 % des Plans“, die Gründe und die Übungen mit ihren Zahlen kommen fertig. Die App rechnet nichts und zeigt keine eigenen Zahlen.
- **Pausiert das Anpassen** (Gedanken an Selbstverletzung in einem Fragebogen), kommt die Hilfe-Zeile als HTML aus der Vorlage des Servers. Nie weglassen.
- Was mit einer Aufgabe geht (abhaken, behalten, Anpassen starten/beenden, verknüpfen, Hevy), sagt der Server je Aufgabe (`ticked`, `can_keep`, `adapt_switch`, `link_to`, `hevy`); die App zeigt nur an, was er anbietet.
- Der Titel in einer anderen App (ADR-0139) kann von anderen gelesen werden: Der Hinweis dazu bleibt am Formular.
- Die Formulare `_forms.html` und `_row.html` des Servers bleiben für die Seite der Fachleute (Vorschläge).

## Prüfen

```
cd frontend && npx vitest run src/features/careplan
```
