# Mitbringbogen und Notfallpass (`features/visit`)

Zwei Seiten in zwei Rahmen (ADR-0052): `/folder/report/` (Rahmen `report`; `?for=<Fassung>`, `?days=`) und `/folder/emergency/` (Rahmen `emergency`).

## Dateien

- `api.ts`: `GET /api/v1/visit/report?kind=&days=`, `PUT /visit/report/questions`, `POST /visit/report/questions/{key}`, `GET`/`PUT /visit/emergency` (Server: `src/visit/api.py`; Logik: `src/visit/views.py`).
- `ReportPage.tsx`: Fassung und Zeitraum wählen, Fragen notieren, drucken; darunter der Bogen. `CardPage.tsx`: Karte und Formular.

## Regeln

- **Der Bogen ist ein fertiges Dokument des Servers** (`document`, HTML aus `visit/_report_document.html` und den Vorlagen der Fachbereiche). Dieselben Vorlagen drucken ihn und zeigen ihn in der Freigabe; die App zeigt ihn nur an und baut nichts davon nach (ADR-0162, Nachtrag „Druckdokumente“). Was die Person getippt hat, ist dort escaped.
- Alles über dem Bogen ist `no-print`; gedruckt wird nur das Dokument (bzw. die Karte in Scheckkartengröße).
- **Der Notfallpass ersetzt weder den Notfalldatensatz der Gesundheitskarte noch eine Patientenverfügung:** Der Satz steht oben und bleibt.
- Medikamente der Karte kommen aus dem Medikationsplan (Server), Anrufkontakte aus dem Adressbuch, höchstens fünf.
- Fragen und Kartendaten sind verschlüsselte Daten der Person: nie in den Speicher des Browsers.

## Prüfen

```
cd frontend && npx vitest run src/features/visit
```
