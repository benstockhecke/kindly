# Fragebögen (`features/questionnaires`)

Drei Seiten in einem Rahmen (`questionnaires`), der Weg durch sie lädt keine Seite (ADR-0050):

- **Liste** `/questionnaires/`: je Fragebogen der letzte Wert und die Erinnerung.
- **Ausfüllen** `/questionnaires/<key>/`.
- **Ergebnis** `/questionnaires/<key>/result/`: Wert, Veränderung, Verlauf, letzte Antworten.

## Dateien

- `api.ts`: `GET /api/v1/questionnaires`, `GET`/`POST /questionnaires/{key}`, `GET /questionnaires/{key}/result`, `PUT /questionnaires/{key}/reminder` (Server: `src/questionnaires/api.py`; Logik: `src/questionnaires/views.py`).
- `Pages.tsx`: alle drei Seiten. `messages.ts`: Texte.

## Regeln

- **Ein Fragebogen ist keine Diagnose:** Der Satz dazu steht immer beim Ergebnis. Was das Ergebnis über eine Veränderung sagt („deutlich weniger Beschwerden …“) und der Bereich in Worten kommen vom Server; die App rechnet und bewertet nichts.
- **Die Hilfe-Zeile** (Telefonseelsorge, Krisenplan) kommt als HTML aus der Vorlage des Servers und erscheint, wenn die Sicherheitsfrage beantwortet wurde. Nie weglassen.
- Welche Fragebögen eine Person hat und ob der Bereich gezeigt wird, entscheidet der Server (ADR-0145).
- Antworten bleiben im Arbeitsspeicher.

## Prüfen

```
cd frontend && npx vitest run src/features/questionnaires
```
