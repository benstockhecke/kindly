# Personen (`features/people`)

Die Seite `/people/` (ADR-0059): wer zuletzt hineingesehen hat, die aktiven Freigaben, die zuletzt geänderten Kontakte, wer mit der Person teilt, und Notizen für die nächste Stunde (ADR-0051).

## Dateien

- `api.ts`: `GET /api/v1/home/people` (Server: `src/home/api.py`, Daten: `src/home/hubs.py`: `people_overview`); Notizen `POST`/`DELETE /api/v1/sharing/notes` (`src/sharing/api.py`).
- `PeoplePage.tsx`: die Übersicht. `Notes.tsx`: Notiz hinterlassen und löschen. `messages.ts`: Texte.

## Regeln

- **Nur eine Übersicht:** Freigaben verwalten, Kontakte bearbeiten und „Mit mir geteilt“ sind Seiten des Servers; hierhin führen gewöhnliche Links.
- **Notizen sind kein Chat.** Der Server prüft, an wen eine Notiz gehen darf (nur eigene aktive Freigaben an ein Konto) und sagt, was gespeichert wurde.
- Namen und Notizen sind Daten der Person: nie in den Speicher des Browsers.

## Prüfen

```
cd frontend && npx vitest run src/features/people
```
