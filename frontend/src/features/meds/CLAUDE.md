# Medikamente und Nahrungsergänzung (`features/meds`)

Zwei Seiten in zwei Rahmen (ADR-0049, ADR-0063): `/medications/` (Rahmen `meds`) und `/medications/supplements/` (Rahmen `supplements`). Die Adresse sagt, was das Formular zeigt: `?edit=<uid>` oder `?add=medication|supplement`.

## Dateien

- `api.ts`: `GET /api/v1/meds?only=`, `POST /meds`, `GET`/`PUT /meds/{uid}`, `POST`/`DELETE /meds/{uid}/photo`, `POST /meds/{uid}/{action}`, `POST /meds/barcode`, `POST /meds/package`, `GET /meds/product/{uid}` (Server: `src/meds/api.py`; Logik: `src/meds/views.py`; Regeln: `src/meds/service.py`).
- `MedsPage.tsx`: Seite. `DayIntake.tsx`: der Plan eines Tages zum Abhaken, heute oder bis 30 Tage zurück (`?day=`); jede Antwort lässt sich zurücknehmen, Einnahmen bei Bedarf eintragen und entfernen (request, 2026-12-14. `MedCard.tsx`: eine Karte. `MedForm.tsx`: Formular. `PackageHelp.tsx`: was kindly auf der Packung gelesen und im Netz gefunden hat (ADR-0065).

## Regeln

- **kindly gibt keinen medizinischen Rat:** Der Satz dazu steht oben auf der Seite und bleibt. Wie die Einnahme lief und welche Nebenwirkungen notiert sind, kommt als fertiger Text vom Server.
- **Das Foto der Packung** geht als Datei (`multipart/form-data`), nicht als JSON; der Server entfernt Ort und Zeit und prüft Art und Größe. Angezeigt wird es über seine Adresse, nie als Daten im Browser gehalten.
- **Nachschlagen im Netz:** Es geht nur Name und Stärke an die Suchmaschine; der Satz dazu steht beim Knopf und bleibt. Beim Foto eines gespeicherten Medikaments wird nur übernommen, was die Person antippt.
- **Barcode und Foto der Vorderseite** (`ProductScan.tsx`, ADR-0174): füllen das Formular aus, bevor gespeichert ist. Ins Netz geht nur die PZN bzw. der gelesene Name mit Stärke; der Barcode wird im Browser gelesen, das Foto auf kindlys Server (Tesseract) und danach verworfen, außer es wird als Packungsfoto mitgespeichert. Gespeichert wird erst mit „Speichern“.
- **„Gilt als genommen“** (ADR-0049, Nachtrag 2026-12-15): Der Server trägt vergangene Einnahmen als `assumed` ein; die App zeigt „gilt als genommen“ und bietet nur „Vergessen“ an.
- Solange der Worker liest oder sucht, fragt die App alle drei Sekunden nach, höchstens zwanzigmal.
- Name, Dosis, Grund und Notiz sind verschlüsselte Daten der Person: nie in den Speicher des Browsers.

## Prüfen

```
cd frontend && npx vitest run src/features/meds
```
