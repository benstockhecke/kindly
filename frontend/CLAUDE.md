# Die App (`frontend/`)

React und TypeScript, gebaut mit Vite (ADR-0162). Django rendert die Hülle (`src/templates/app/shell.html`), die App füllt den Inhalt und holt ihre Daten über `/api/v1/`.

## Wo was liegt

- `src/features/<name>/`: eine Funktion mit Seiten, Bausteinen, `messages.ts`, Stilen, Tests und eigener `CLAUDE.md`. **Für eine Änderung reicht fast immer dieser Ordner.**
- `src/app/`: Start (`boot.ts`), Adressen (`router.tsx`), Rahmen (`frames.ts`: zwischen Rahmen lädt die Seite ganz), Texte (`i18n.ts`), Zahlen und Zeiten (`format.ts`), Seitentitel (`page.ts`).
- `src/api/`: der Client (`client.ts`) und die erzeugten Typen (`schema.d.ts`, nie von Hand ändern).
- `src/ui/`: Bausteine, die mehrere Funktionen brauchen (bisher `Icon.tsx`).
- `tests/rules.test.ts`: die Regeln der Architektur als Tests.
- `../shared/openapi.json`, `../shared/routes.json`: der Vertrag mit dem Server.

## Regeln (alle als Test geprüft)

- Keine Datei über 400 Zeilen.
- Eine Funktion importiert nie eine andere Funktion.
- Gesundheitsdaten bleiben im Arbeitsspeicher: kein `localStorage`, `sessionStorage`, `indexedDB` außerhalb von `app/storage.ts`.
- Jeder sichtbare Text steht in `messages.ts`. Wer anredet, braucht `du` und `sie`.
- Zahlen, Datum und Uhrzeit immer über `app/format.ts` (Sprache und Zeitzone der Person).
- Keine Inline-Stile im HTML; `style={{…}}` in React ist erlaubt (es setzt Eigenschaften, kein Attribut).

## Eine Seite umziehen

1. Server: `src/<app>/api.py` mit typisierten Ein- und Ausgaben, Tests in `tests/`.
2. `manage.py api_schema > shared/openapi.json`, dann `npm run gen`.
3. `src/features/<name>/` anlegen: `api.ts`, Seite, `messages.ts`, Tests, `CLAUDE.md`.
4. Adresse in `src/<app>/urls.py` auf `spa.shell(...)` stellen, Route in `src/app/router.tsx` eintragen, `manage.py app_routes > shared/routes.json`.
5. Alte Ansicht, Vorlage, Skript und Stile löschen; die alten Seitentests auf die API umstellen.

## Befehle

Node 22 ist nötig (`.nvmrc`). Liegt es unter `~/.local`: `export PATH=$HOME/.local/node22/bin:$PATH`.

```
npm run check                             # Vertrag, Lint, Tests, Build: alles
npx vitest run src/features/night         # nur eine Funktion, in Sekunden
npm run format                            # Biome formatiert und sortiert Importe
```
