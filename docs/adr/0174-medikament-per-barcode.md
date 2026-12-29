# ADR-0174: Medikament per Barcode oder Foto der Packung eintragen

- Status: Angenommen
- Datum: 2026-12-13
- Anlass: Ben am 2026-12-13: „Ich will die Möglichkeit haben, ein Medikament aus der App zu fotografieren (Front oder Barcode) und die Daten dann automatisch eintragen zu lassen.“ Auf die Wahl zwischen Barcode und Foto an den KI-Anbieter: „1. Barcode, 2. über Kagi API sollte das auch mit einer einfachen Suche ohne KI gehen.“ Dann: „Medikamente sollen auch via Foto, OCR und Kagi eingetragen werden.“

## Entscheidung

1. **Barcode im Browser lesen:**
   - „Barcode scannen“ im Medikamenten-Formular öffnet die Kamera als Foto (`capture="environment"`).
   - Der Browser liest den Code selbst (`BarcodeDetector`: Code 39, Data Matrix, EAN-13). Das Foto verlässt das Gerät nicht.
   - Wo der Browser das nicht kann, etwa Safari auf dem iPhone, erscheint der Knopf nicht. Name und Foto der Packung (ADR-0065) bleiben dort der Weg.
2. **PZN finden** (`meds/lookup.pzn_of`): Gelesen werden Code 39 (`-` plus PZN), die Data Matrix von securPharm (PPN `9N11` plus PZN oder NTIN `04150` plus PZN) und die blanke Nummer. Eine alte siebenstellige PZN bekommt eine führende Null.
3. **Nachschlagen ohne KI** (`look_up_pzn`):
   - Der Worker sucht „PZN <Nummer>“ über die Kagi Search API, wie die Wirkstoffsuche (ADR-0065). Nur die Nummer verlässt kindly, nichts über die Person.
   - Aus den Titeln der Apotheken-Seiten nimmt kindly den Produktnamen, auf den sich die meisten einigen, ohne Packungsgröße. Dazu kommen Stärke, Darreichung (aus Wörtern wie „Filmtabletten“, „Tropfen“, „Spray“) und der Wirkstoff aus den Texten.
   - Fehlt der Wirkstoff, folgt die übliche Wirkstoffsuche mit dem gefundenen Namen.
4. **Ins Formular:**
   - Die Seite fragt alle 2 Sekunden nach, höchstens eine Minute lang.
   - Gefundene Werte ersetzen die Felder Name, Stärke, Wirkstoff und Darreichung. Leere Ergebnisse lassen das Eingetippte stehen.
   - Gespeichert wird erst mit „Speichern“. Die Quellen stehen als Links daneben, mit der Bitte, die Angaben mit der Packung zu vergleichen.
5. **Foto der Vorderseite** (`POST /api/v1/meds/package`, `look_up_photo`):
   - „Packung fotografieren“ schickt das Foto an kindly. Es gelten dieselben Prüfungen wie beim Packungsfoto (ADR-0064): nur JPEG und PNG, ohne Ort und Zeit, höchstens 1600 Pixel.
   - Der Worker liest es mit Tesseract auf kindlys eigenem Server (ADR-0065). Die größte Schrift gilt als Name, die Stärke kommt aus dem Text („50 mg“), die Darreichung aus Wörtern wie „Filmtabletten“.
   - Mit eingeschalteter Produktsuche sucht er „Name Stärke“ über Kagi, ohne KI. Name, Darreichung und Wirkstoff kommen dann aus den Treffern, solange die Treffer vom selben Produkt handeln. Ohne Suche bleibt, was gelesen wurde.
   - Das Foto wird nach dem Lesen aus dem Nachschlagen gelöscht, auch wenn das Lesen scheitert. Als Packungsfoto bleibt es nur, wenn die Person das Formular speichert.
   - Die gelesenen Zeilen stehen unter dem Formular zum Antippen, falls der Name eine andere Zeile ist.
   - Das klappt in jedem Browser, auch auf dem iPhone.
6. **Speicher:** Das Nachschlagen nutzt `MedicationLookup` ohne Medikament (`medication` darf leer sein), verschlüsselt wie bisher. Ein neuer Scan löscht den vorigen.

## Alternativen

- **Foto der Vorderseite an den KI-Anbieter der Person:** erkennt am meisten, schickt aber ein Foto des Medikaments in die USA. Von Ben nicht gewählt; das Foto wird stattdessen auf kindlys eigenem Server gelesen.
- **Barcode auf dem Server lesen** (zxing-cpp, Apache-2.0): Das ginge auch auf dem iPhone, braucht aber eine neue Abhängigkeit und das Foto auf dem Server. Später möglich, wenn iPhone-Nutzer es brauchen.
- **Arzneimittel-Datenbank (ABDA):** genau, aber kostenpflichtig und nur mit Lizenz.

## Konsequenzen

- Ohne Kagi-Schlüssel (`KINDLY_KAGI_API_KEY`) sagt der Scan, dass die Produktsuche nicht eingerichtet ist.
- Die Erkennung des Namens hängt an den Titeln der Apotheken-Seiten. Die Person prüft und korrigiert.

## Regulatorik

- Keine neue Zweckbestimmung, kein Medizinprodukt (grün): Es wird nur eingetragen, was auf der Packung steht.
- Neuer Datenweg: die PZN an Kagi, wie schon der Produktname (ADR-0065). Sie ist keine personenbezogene Angabe. Vom Foto geht nur der gelesene Name mit Stärke an Kagi, nie das Bild.
