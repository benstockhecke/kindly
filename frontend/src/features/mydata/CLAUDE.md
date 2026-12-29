# Lese-Seiten von „Meine Daten“ (`features/mydata`)

Drei Seiten, die zeigen, was hereingekommen ist, ohne selbst etwas zu ändern:

- **Gewohnheiten** `/values/habits/` (aus Habitify, ADR-0092): sieben Tage je Gewohnheit. Keine Serien, keine Prozente (ADR-0110).
- **Mahlzeiten** `/values/meals/` (ADR-0056): ein Tag aus dem Ernährungstagebuch und die geschätzten Nährstoffe (ADR-0089). `?d=<Tag>` öffnet einen Tag.
- **Alle Einträge** `/values/entries/`: alles selbst Eingetragene, je zwei Wochen; `?kind=` und `?until=` wie bisher.

Jede hat ihren eigenen Rahmen (`habits`, `meals`, `entries`): Die Reiter darüber baut der Server.

## Dateien

- `api.ts`: `GET /api/v1/health/habits`, `/health/meals/{day}`, `/health/entries` (Server: `src/health/api.py`).
- `HabitsPage.tsx`, `MealsPage.tsx`, `EntriesPage.tsx`; `State.tsx` (lädt, Fehler); `messages.ts`.

## Regeln

- **Nährstoffe sind Schätzungen**, keine Messungen: Der Hinweis und die Quellen bleiben immer sichtbar. Der Server rechnet und rundet (`shown`), die App schreibt nur.
- Blättern (Tag, ältere Einträge, Art) ändert nur den Inhalt; die Adresse bleibt.
- Ein Eintrag führt auf die Seite, auf der er geändert wird: gewöhnlicher Link.

## Prüfen

```
cd frontend && npx vitest run src/features/mydata
```
