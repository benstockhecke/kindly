# Dokumente (`features/documents`)

Zwei Seiten in einem Rahmen (`documents`, ADR-0044): die Liste `/documents/` (`?category=<Art>`) mit dem Hochladen, und ein Dokument `/documents/<uid>/`.

## Dateien

- `api.ts`: `GET /api/v1/documents?category=`, `POST /documents` (Datei als Formular), `GET`/`PUT`/`DELETE /documents/{uid}`, `POST /documents/{uid}/read`, `POST /documents/{uid}/take` (Server: `src/documents/api.py`; Logik: `src/documents/views.py`).
- `ListPage.tsx`: Liste und Hochladen. `DocPage.tsx`: ein Dokument. `FoundValues.tsx`: die gelesenen Laborwerte zum Übernehmen.

## Regeln

- **Die Datei geht nie durch die App:** Der Server liefert sie unter `file` in einer Sandbox aus; ein Bild wird per `<img>` gezeigt, ein PDF nur heruntergeladen (es kann Skripte tragen).
- **Der Dateiname wird nie gesendet** (DA-14: er kann die Person nennen); der Titel wird getippt oder aus Art und Datum gebildet.
- **Gelesene Laborwerte sind Vorschläge:** Die Zeile des Befunds steht dabei, der Hinweis „bitte vergleichen“ bleibt. Übernommen wird nur, was angehakt ist; der Server prüft Wert, Einheit und Plausibilität und sagt, was er nicht übernommen hat.
- Solange der Worker liest, fragt die App alle vier Sekunden nach, höchstens zwanzigmal.
- Titel, Notiz und Inhalt sind verschlüsselte Daten der Person: nie in den Speicher des Browsers.

## Prüfen

```
cd frontend && npx vitest run src/features/documents
```
