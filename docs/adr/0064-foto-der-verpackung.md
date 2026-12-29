# ADR-0064: Foto der Verpackung

- Status: Angenommen (Ben 2026-12-04: „man soll für Medikamente und Nahrungsergänzung ein einfaches Foto der Verpackung hochladen können“)
- Datum: 2026-12-04

## Kontext

Ein Foto der Packung hilft, ein Mittel wiederzuerkennen, etwa beim Nachkaufen, beim Arztgespräch oder wenn Angehörige helfen. Fotos vom Handy tragen oft Ort und Zeit der Aufnahme in sich, und sie sind Gesundheitsdaten.

## Entscheidung

1. **Ein Foto je Medikament oder Nahrungsergänzung**, eigene Tabelle `meds_photo` mit RLS wie alle eigenen Daten. Beim Löschen des Mittels wird das Foto mitgelöscht.
2. **Wie ein Dokument behandelt** (ADR-0044):
   - nur JPEG und PNG, erkannt an den ersten Bytes;
   - das Bild wird neu geschrieben, also ohne Metadaten wie Ort und Zeit;
   - auf höchstens 1600 px verkleinert, als JPEG gespeichert;
   - mit eigenem Schlüssel verschlüsselt (ChaCha20-Poly1305), der Schlüssel liegt verschlüsselt mit dem Notiz-Schlüssel.
3. **Nur für die Person:**
   - Abgerufen wird das Foto über eine eigene Adresse, nur mit Anmeldung, mit `no-store` und einer CSP mit `sandbox`.
   - Es ist nicht Teil der Freigabe, weder auf der Fachseite noch im Mitbringbogen.
   - Im Datenexport ist es als Base64 enthalten.
4. **Oberfläche:**
   - Das Feld „Foto der Verpackung (optional)“ steht im Formular gleich bei Name und Darreichung, nicht unter „Weitere Angaben“, weil es schnell gehen soll.
   - Auf dem Tablet zeigt das System „Foto aufnehmen“ oder „Mediathek“.
   - Beim Ändern gibt es „ersetzen“ und „Foto entfernen“.
   - Auf der Karte steht ein kleines Vorschaubild rechts; Antippen öffnet das Foto groß.
5. **Fehler:** Lässt sich das Bild nicht lesen, wird der Eintrag trotzdem gespeichert, und die Meldung sagt, was fehlt.

## Alternativen

- **Name und Stärke per Texterkennung aus dem Foto füllen:** Das ist bequem, braucht aber eine neue Abhängigkeit (z. B. Tesseract, Apache-2.0) oder einen externen Dienst. Später möglich.
- **Foto mit Fachleuten teilen:** Das hilft beim Erkennen, gibt aber mehr preis. Erst auf Bens Wunsch.
- **Mehrere Fotos (Vorder- und Rückseite):** Das macht die Oberfläche schwerer. Ein Foto reicht zum Wiedererkennen.

## Konsequenzen

- Der Datenexport wird mit Fotos größer, bei etwa 200 KB je Foto bleibt er handhabbar.
- Die Berechtigungen für die neue Tabelle stehen in `core/grants_data.sql`, nur für die Web-Rolle.
