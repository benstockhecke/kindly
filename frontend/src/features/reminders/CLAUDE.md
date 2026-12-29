# Erinnerungen (`features/reminders`)

Die Seite `/reminders/` (ADR-0048): was heute fällig ist („fertig“, „heute nicht“), die eigenen Erinnerungen und eine neue. kindly erinnert unter „Heute“ und, wenn gewünscht, per E-Mail, die nie sagt, worum es geht.

## Dateien

- `api.ts`: `GET`/`POST /api/v1/reminders`, `POST /api/v1/reminders/{uid}/{toggle|email|delete}`, `POST /api/v1/reminders/done` (Server: `src/reminders/api.py`; Logik: `src/reminders/views.py`: `overview`, `act`, `settle`).
- `RemindersPage.tsx`: Seite. `NewReminder.tsx`: das Formular. `messages.ts`, `reminders.css`.

## Regeln

- **Erinnerungen von Medikamenten, Aufgaben und Fragebögen** werden dort geändert, wo sie herkommen (`own: false`): hier nur pausieren und E-Mail.
- **„Fertig“ kann mehr tun** als abhaken (ein Medikament gilt als genommen): Das entscheidet der Server.
- Der Text einer eigenen Erinnerung liegt verschlüsselt; die App hält ihn nur im Arbeitsspeicher.

## Prüfen

```
cd frontend && npx vitest run src/features/reminders
```
