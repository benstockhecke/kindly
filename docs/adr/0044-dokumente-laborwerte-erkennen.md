# ADR-0044: Dokumente, Laborwerte aus Befunden übernehmen, Dokumente teilen

- Status: Angenommen
- Datum: 2026-12-04
- Baut auf: [ADR-0011](0011-datei-eingang.md) (Dateien als unvertrauenswürdige Eingabe), [ADR-0041](0041-psychische-gesundheit-tagebuch-themen.md) (Schlüssel für Notizen), [ADR-0033](0033-kontoarten-und-freigabewege.md) (Freigaben)

## Kontext

Ben wünscht einen Bereich für Dokumente:
- teilbar mit Fachkonten, nach Art oder einzeln;
- Laborbefunde sollen ihre Werte anbieten: Texterkennung und ein Parser.

Er hat die vorgeschlagenen Abhängigkeiten freigegeben: Pillow (MIT-CMU), pypdfium2 (BSD-3-Clause/Apache-2.0) und Tesseract (Apache-2.0).

## Entscheidung

1. **Dokumente** (Hauptmenü „Dokumente“, App `documents`):
   - **Formate:** PDF, JPEG oder PNG bis 20 MB, erkannt an den ersten Bytes, nie am Namen.
   - **Bilder:** Sie werden neu geschrieben, ohne Ort und Zeitpunkt der Aufnahme und mit richtiger Drehung.
   - **Angaben:** Art (Laborbefund, Arztbrief, Befund oder Bildgebung, Rezept oder Überweisung, Bescheinigung, Sonstiges), Titel, Datum, Absender aus dem Adressbuch, eigene Notiz.
2. **Verschlüsselung:**
   - Jedes Dokument hat einen eigenen Zufallsschlüssel (ChaCha20-Poly1305).
   - Dieser Schlüssel und die Notiz liegen verschlüsselt mit dem Schlüssel für Notizen, gebunden an Pseudonym und Dokument.
   - Web und Worker können öffnen, Datenbank und Sicherungen nicht. Der Datenexport enthält die Dateien.
3. **Anzeige:**
   - Bilder auf der Seite, die Datei abgeschottet ausgeliefert (CSP `sandbox`, `nosniff`).
   - PDFs werden immer heruntergeladen und vom Gerät geöffnet, nie in kindly, weil ein PDF Skripte enthalten kann.
4. **Laborwerte übernehmen** (`documents/labread.py`, im Worker):
   - Ein Laborbefund wird nach dem Hochladen gelesen:
     - Text-PDF mit pypdfium2;
     - Seiten ohne Text und Fotos mit Tesseract (Deutsch), höchstens 6 Seiten, 60 Sekunden je Seite.
   - **Parser:** Eine Zeile, die mit einem Namen aus dem Katalog oder einer üblichen deutschen Bezeichnung beginnt (HbA1c vor Hb), liefert Wert, Einheit und Referenzbereich. Dazu das Entnahmedatum.
   - **Einheiten** werden auf die Katalog-Schreibweise abgebildet. Unbekannte zeigt die Seite an und rät sie nie.
   - **Bestätigung:** Die Person sieht die Werte neben der Zeile aus dem Dokument, korrigiert sie und übernimmt die gewählten.
   - **Gespeichert** wird erst dann, als Laborwert wie von Hand eingetragen, mit Verweis auf das Dokument.
5. **Teilen:**
   - Eine Freigabe an ein Konto kann Arten von Dokumenten (auch später hochgeladene) und einzelne Dokumente enthalten.
   - Gastlinks nie.
   - **Datenbankregel:** Ein Dokument ist für ein Konto lesbar, wenn eine aktive Freigabe seine Art oder das Dokument selbst nennt. Nur die teilende Person ändert diese Angaben (Trigger).
   - Fachleute sehen die Dokumente in der Personenansicht; jeder Abruf zählt als Zugriff.

## Alternativen

- **Poppler zum Umwandeln von PDF-Seiten:** steht unter GPL. pypdfium2 leistet dasselbe mit permissiver Lizenz.
- **Erkennung per KI:** robuster bei ungewöhnlichen Layouts, aber der Befund ginge an einen Anbieter. Später mit dem Assistenten und Einwilligung.
- **Dokumente nur für den Worker entschlüsselbar** (wie ADR-0011): die Person könnte ihre Dokumente dann nicht einfach ansehen.

## Konsequenzen

- **Größe:** Das Image wird durch Tesseract größer (etwa 30 MB).
- **Erkennungsquote:** Sie hängt vom Labor ab. Neue Bezeichnungen kommen in `SYNONYMS`, neue Schreibweisen von Einheiten in `UNITS`.
- **Speicher:** Dokumente liegen verschlüsselt in der Datenbank (bytea). Bei vielen großen Dateien wäre der Dateispeicher aus ADR-0011 die bessere Ablage.
