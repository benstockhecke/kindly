# Datenquellen (`features/sources`)

Die Seiten unter `/sources/` (ADR-0006, ADR-0030, ADR-0031): Übersicht, eine Datenquelle, und die Rückfragen vor dem Verbinden, Trennen, Löschen und bei Geräten. **Dateien hochladen (`/sources/<quelle>/upload/`) bleibt eine Seite des Servers:** Er verschlüsselt die Datei schon beim Eintreffen (`src/sources/uploads.py`).

- `api.ts`: `/api/v1/sources` (Server: `src/sources/api.py`; Logik: `src/sources/views.py`: `overview_data`, `source_page`, `ASK`).
- `Pages.tsx`: `SourcesPage` (Übersicht), `SourcePage` (eine Quelle). `AskPage.tsx`: eine Rückfrage. `parts.tsx`: gemeinsame Kleinteile.
- `route.tsx`: die Adressen; `QUESTIONS` ordnet jede Rückfrage-Adresse dem zu, was der Server fragt.

## Regeln

- **Was kindly über eine Quelle sagt, formuliert der Server** (ADR-0162, Nachtrag „Befunde“): Störungen mit Grund und nächstem Versuch, Stand der Verbindung, Abrufe, Geräte, Läufe kommen als HTML aus `sources/_detail.html`; die Erklärungen vor dem Verbinden (auch der Risikohinweis) aus `sources/_ask_*.html`. Nie hier nachformulieren.
- **Schlüssel und Passwörter:** Die Felder sind die des Servers (`ui/ServerForm.tsx`); ein Geheimnis kommt nie zurück in die Seite, auch nicht nach einem Fehler. Nichts davon merken (kein Speicher, kein Log).
- **Frische Anmeldung** für Verbinden, Trennen, Löschen, Geräte: Der Server prüft sie an der API; bei 401 lädt `api/client.ts` die Seite neu, dort fragt er nach dem Passwort.
- **Wohin es nach einer Rückfrage geht, sagt der Server** (`next`): eine Seite dieses Rahmens in der App, alles andere (die Zustimmungsseite der Quelle bei OAuth, die Upload-Seite) durch Laden.
- Eine Quelle „in Prüfung“ fragt alle fünf Sekunden nach (`sourceQuery`).

## Prüfen

```
cd frontend && npx vitest run src/features/sources
```
