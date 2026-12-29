# Themen und Funktionen (`features/modules`)

Die Seite `/settings/modules/` (ADR-0058, ADR-0068, ADR-0070, ADR-0082): Themen (Pakete) als Einstieg, einzelne Funktionen (Module) an- und ausschalten, was die Datenquellen füllen, und eine Funktion, die eine andere Seite braucht (`?missing=`).

- `api.ts`: `GET /api/v1/modules` (die Adresse der Seite sagt den Rest) und `POST /api/v1/modules` (eine Aktion; Server: `src/modules/api.py`, Logik: `src/modules/views.py`: `page_data`, `act`).
- `ModulesPage.tsx`: die Seite. `PackageCard.tsx`: ein Thema mit seinen Bausteinen.

## Regeln

- **Nach jeder Änderung wird die Seite neu geladen** (`act` → `window.location.assign(next)`): Menü und Reiter folgen den Funktionen, und was der Server dazu sagt, wartet in seinen Meldungen auf diese Seite. Kein eigener Zustand „an/aus“ in der App.
- **Der Hinweis zum Drang** (Funktion „Skills“, ADR-0042) muss bestätigt sein, bevor sie angeht: Das Häkchen ist nie vorbelegt; ob es nötig ist, sagt der Server (`consent`). Fehlt es, schickt der Server zurück zur Seite.
- **Ausschalten eines Themas fragt an Ort und Stelle nach**, mit dem Satz des Servers (was ausgeht, was bleibt). Daten bleiben immer.
- Die Seite, die eine fehlende Funktion braucht, schickt hierher (`modules/middleware.py`); der Kasten oben schaltet sie ein.

## Prüfen

```
cd frontend && npx vitest run src/features/modules
```
