# Wegweiser-Seiten (`features/hubs`)

Seiten aus großen Kacheln, die weiterführen (ADR-0059, ADR-0067): „Eintragen“ (`/enter/`) und „Meine Themen“ (`/topics/`). Jede hat ihren eigenen Rahmen (`entry`, `themes`), ein Wechsel zwischen ihnen lädt die Seite ganz.

## Dateien

- `api.ts`: `GET /api/v1/home/entry`, `GET /api/v1/home/topics` (Server: `src/home/api.py`, Kacheln: `src/home/hubs.py`).
- `Pages.tsx`: beide Seiten. `messages.ts`: Texte. Die Kacheln selbst: `ui/Tiles.tsx` (Variante `compact` nur für „Eintragen“).
- „Eintragen“ (ADR-0166): Gruppen, „Zuletzt“ und Status „heute“ kommen fertig vom Server (`src/home/hubs.py`, `src/home/usage.py`); die App setzt nur den Text des Status zusammen und den Linknamen (Titel, Beschreibung, Status).

## Regeln

- **Welche Kacheln es gibt, entscheidet der Server** (eingeschaltete Funktionen und Themen). Die App filtert nicht.
- Ein einzelnes Thema führt der Server direkt auf dessen Seite; die App sieht `/topics/` nur bei null oder mehreren.
- Die Ziele der Kacheln sind Seiten, die noch der Server baut: gewöhnliche Links, kein Wechsel in der App.

## Prüfen

```
cd frontend && npx vitest run src/features/hubs
```
