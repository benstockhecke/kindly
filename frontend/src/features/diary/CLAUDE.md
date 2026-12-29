# Tagebuch (`features/diary`)

Vier Seiten in drei Rahmen (ADR-0041, ADR-0042):

- **Heute** `/mind/diary/` (Rahmen `diary`): „Wie geht es dir gerade?“, heutige Einträge, Rückblick auf den Tag (`?review=1` klappt ihn auf).
- **Verlauf** `/mind/diary/history/` (`?m=2026-11`) und **ein Tag** `/mind/diary/day/<Tag>/` (Rahmen `mindhistory`).
- **Wochenkarte** `/mind/diary/week/` (`?w=-1`; Rahmen `mindweek`).

## Dateien

- `api.ts`: `GET /api/v1/mind/diary`, `POST /mind/moment`, `PUT /mind/review`, `DELETE /mind/entries/{key}`, `GET /mind/month?m=`, `GET /mind/day/{day}`, `GET /mind/week?w=` (Server: `src/mind/api.py`; Logik: `src/mind/views.py`).
- `TodayPage.tsx`: Heute mit beiden Formularen. `HistoryPages.tsx`: Monat, Tag, Wochenkarte. `parts.tsx`: ein Eintrag, Wörter zum Ankreuzen, Skills. Der Regler ist `ui/Slider.tsx` (auch im Check-in der Startseite).

## Regeln

- **Ein Regler zählt nur, wenn er berührt wurde:** Gesendet werden nur gesetzte Werte (`given`). „keine Angabe“ nimmt einen Wert zurück.
- **Nach dem Speichern sagt der Server, was zu sagen ist** (eigene Skills bei hoher Anspannung, die Hilfe-Zeile nach starkem Drang). Die App zeigt es an; sie bewertet keine Werte, blockiert nichts und meldet nichts weiter.
- **Die Hilfe-Zeile** (Telefonseelsorge, Krisenplan) steht immer am Fuß von „Heute“, als HTML aus der Vorlage des Servers. Nie weglassen.
- **Drang und Selbstverletzung:** jede Antwort freiwillig, der Hinweis dazu bleibt; in Einträgen nur gezeigt, wenn nicht null (`quiet`, `no_urges` kommen vom Server).
- Leere Tage und leere Felder der Wochenkarte bleiben leer (kein Eintrag ist nicht null). Keine Zählung von Tagen, keine Serien (ADR-0110).
- Notizen sind verschlüsselte Daten der Person: nie in den Speicher des Browsers.

## Prüfen

```
cd frontend && npx vitest run src/features/diary
```
