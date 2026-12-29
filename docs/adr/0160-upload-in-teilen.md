# ADR-0160: Große Uploads in Teilen

- Status: Angenommen
- Datum: 2026-12-11
- Ergänzt: ADR-0011 (Dateieingang)

## Kontext

Die erste SD-Karte eines CPAP-Geräts hat oft 1 GB und mehr, ein Apple-Health-Export ebenso (ADR-0159). Bisher ging der Upload in **einer** Anfrage:

- Gunicorn beendet eine Anfrage nach 900 Sekunden. Unter etwa 9,5 Mbit/s Upload reißt 1 GB deshalb wortlos ab.
- Es gibt keinen Fortschritt und kein Fortsetzen nach einem Abbruch.
- Ein großer Upload belegt einen von drei Workern.

Ben hat sich am 2026-12-11 für Upload in Teilen (B) und Entlastung beim CPAP (C) entschieden.

## Entscheidung

**B: Upload in Teilen von 8 MiB.** Das Skript der Upload-Seite (`static/js/upload.js`) sendet:

1. `start`: Größe, Zeitzone, Gerät. Die Grenze der Quelle, der Platz der Person (20 GB) und die frische Anmeldung werden geprüft wie beim Formular.
2. `piece/<n>`: Ein Teil ist der Rumpf der Anfrage. Er wird beim Empfang verschlüsselt und als **eigener Blob mit eigenem Schlüssel** gespeichert (`Blob.upload`, `Blob.piece`). Grund: Der Webprozess hält den Schlüssel einer Datei nur für die Dauer einer Anfrage und kann ihn später nicht auspacken. Ein erneut gesendetes Teil ersetzt das alte.
3. `state`: Welche Teile angekommen sind. Nach einem Abbruch oder Neuladen geht es beim ersten fehlenden Teil weiter. Der Browser merkt sich den Upload anhand von Dateiname, Größe und Änderungsdatum.
4. `finish`: Erst wenn alle Teile da sind und zusammen die angekündigte Größe haben, wartet der Upload auf den Worker. Der Worker liest die Teile nacheinander wie eine Datei (`files.PiecesReader`, sprungfähig für ZIP) und löscht sie danach.

**Abbrüche:**
- Das Skript versucht ein Teil bis zu 30 Mal, mit wachsenden Pausen bis zu einer Minute. Ohne Netz wartet es und sagt das.
- Ein Upload ohne neues Teil seit zwei Tagen wird entfernt (`last_piece_at`).
- „Upload abbrechen“ entfernt die Teile sofort.

**Ohne JavaScript** bleibt das Formular mit einer Anfrage wie bisher.

**C: Entlastung beim CPAP.**
- Auf der ResMed-Seite kann man am Computer den **Ordner der Karte** wählen. Das Skript packt ihn im Browser als ZIP ohne Kompression. Die Dateien werden dabei nur gelesen, um die Prüfsumme zu bilden, und nie ganz in den Speicher geholt.
- Ein vorausgewähltes Kästchen lässt die genauen Aufzeichnungen weg (`*_BRP`, `*_PLD`, `*_SA2`, `*_SAD` in DATALOG). Sie machen den Großteil der Karte aus. Nutzung, AHI, Leckage, Druck und Ereignisse bleiben.
- Ein Hinweis sagt, dass der erste Upload groß sein kann und später die neuen Tagesordner genügen.

## Alternativen

- **Längere Frist für Gunicorn und Worker mit Threads:** Das hilft bei langsamen Leitungen, aber ohne Fortschritt und ohne Fortsetzen; ein Abbruch bei 90 % kostet alles.
- **Fertiges Protokoll (tus) mit Bibliothek:** Das wäre eine neue Abhängigkeit für wenige Zeilen eigener Logik.
- **Ein Schlüssel für alle Teile:** Der Webprozess müsste ihn zwischen Anfragen aufbewahren, also im Klartext speichern. Das widerspricht ADR-0011.

## Konsequenzen

- **Datenbank:** Migration `sources/0021`: `Blob.upload`, `Blob.piece`, `FileUpload.last_piece_at`. Der Webprozess darf genau diese Spalten zusätzlich lesen und setzen (`core/grants_data.sql`).
- **Kosten der Teile:** Ein Teil kostet eine Anfrage und einen Blob, bei 1 GB also 128 Anfragen. Kein Worker bleibt länger als Sekunden belegt.
- **Grenzen:** Der ZIP aus dem Ordner ist ein einfaches ZIP ohne ZIP64. Ein Ordner muss unter 4 GB und 65.000 Dateien bleiben, sonst sagt die Seite, dass er zu groß ist.
- **Produktion:** Die Zeitgrenzen eines vorgeschalteten Relays spielen keine Rolle mehr, weil jede Anfrage kurz ist.

## Regulatorik

- Keine Änderung an Zweck, Empfängern oder Speicherdauer.
- Die Teile sind wie bisher verschlüsselt und werden nach dem Import gelöscht.
- `docs/recht/datenarten.md`: `sources.Blob` umfasst jetzt auch die Teile eines Uploads.


## Nachtrag (2026-12-13)

Ben: „Ich will, dass der Uploader nur das hochlädt, was nicht schon vorhanden ist, bzw. was korrupt übertragen wurde.“

- Vor dem Packen eines Ordners fragt die Seite, welche Dateien kindly von dieser Quelle schon hat (`GET …/upload/known/`: Pfad, Größe, SHA-256).
- Eine Datei mit gleichem Pfad, gleicher Größe und gleicher Prüfsumme geht nicht noch einmal mit. Die Prüfsumme rechnet der Browser (Web Crypto). Was abweicht, geht neu: auf der Karte geändert oder beim letzten Mal kaputt angekommen.
- Ist alles schon da, sagt die Seite das und lädt nichts hoch.
