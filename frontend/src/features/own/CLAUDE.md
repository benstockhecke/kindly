# Eigene Einträge (`features/own`)

Die Seite `/values/own/` (ADR-0040): je Bereich ein Abschnitt mit den Werten, die sich von Hand eintragen lassen; darunter die letzten Eingaben mit dem, was kindly daraus berechnet hat. `?open=<Bereich>` klappt einen Abschnitt auf (so verlinken die Kacheln von „Eintragen“).

## Dateien

- `api.ts`: `GET`/`POST /api/v1/health/own`, `DELETE /api/v1/health/own/{pk}` (Server: `src/health/api.py`; Logik: `src/health/views.py`: `own_sections`, `save_own`, `own_rows`, `drop_own`).
- `OwnPage.tsx`: Seite und letzte Eingaben. `Section.tsx`: ein Bereich mit seinem Formular. `messages.ts`.

## Regeln

- **Zahlen gehen wie getippt an den Server** („81,4“). Er liest sie, prüft Plausibilität und Datum und sagt je Feld, was nicht stimmt; die App prüft nichts selbst.
- **Berechnungen** (Körperfett, Taille-zu-Größe) macht der Server beim Speichern; die App nennt nur, was im Profil dafür fehlt.
- Auch das alte Formular an dieser Adresse speichert noch (Seiten des Servers nutzen es); Fehler kommen dann als Meldung.

## Prüfen

```
cd frontend && npx vitest run src/features/own
```
