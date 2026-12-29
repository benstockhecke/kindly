# ADR-0031: Datenquellen als Übersicht mit Modulseiten

- Status: Angenommen
- Datum: 2026-12-03

## Kontext

Die Seite „Datenquellen“ zeigte alle Quellen untereinander mit allen Einzelheiten: Tabellen je Datenart, Fehler, Läufe und Datenartenwahl. Das war unübersichtlich, und die Tabelle lief auf schmalen Fenstern aus dem Rahmen.

Ben wünscht eine Ansicht wie bei intervals.icu: auf einen Blick, welche Module aktiv sind, welchen Status sie haben und welche es noch gibt. Einstellungen, Schlüssel und die zuletzt abgerufenen Daten sollen erst nach einem Klick auf das Modul erscheinen.

## Entscheidung

- **Übersicht** (`/sources/`), zweigeteilt:
  - **„Deine Quellen“** als Kacheln mit Logo, Name und Status. Der Status steht als Zeichen und Text: ✓ verbunden, … wird geprüft, ! braucht deine Aufmerksamkeit, ✕ Abruf gestört.
  - Dazu je Kachel der letzte Abruf beziehungsweise Upload und „n von m Datenarten aktiv“. Gestörte Quellen haben zusätzlich einen roten Rand.
  - **„Weitere Quellen“**: noch nicht verbundene Module mit einer Zeile, was sie bringen (`Adapter.summary`), und wie sie angebunden werden (persönlicher Schlüssel oder Datei-Upload).
- **Modulseite** (`/sources/<quelle>/`):
  - Status und Fehlerhinweis (ADR-0029), Verbindung mit Abrufabstand, Schlüssel und den Aktionen „Jetzt abrufen“, „Schlüssel ändern“ und „Trennen“.
  - Die neuesten Werte aus dieser Quelle mit Link zum Verlauf, dazu der Abruf je Datenart in einer kompakteren Tabelle, die bei Bedarf seitlich scrollt.
  - Die Datenarten mit An/Aus (ADR-0030) und die letzten Läufe.
  - Bei Dateiquellen außerdem Geräte und Uploads.
  - Nicht verbundene Module zeigen, was kindly von dort übernehmen würde, und den Weg zum Verbinden.
- **Aktionen** wie Abrufen, Datenarten wählen und Hochladen führen zurück auf die Modulseite, nicht auf die Übersicht.
- **Logos:** kindly liefert keine Herstellerlogos mit. Sie sind Marken und nicht frei lizenziert, und das Repository nimmt nur frei lizenzierte Inhalte auf.
  - Ohne Logo zeigt die Kachel die Anfangsbuchstaben.
  - Legt man eine Datei `static/sources/logos/<quelle>.svg` oder `.png` ab, erscheint sie automatisch (`sources.modules.logo`).

## Alternativen

- **Alles auf einer Seite, nur aufgeklappt:** Das bliebe lang, und der Status wäre weiterhin nicht auf einen Blick sichtbar.
- **Herstellerlogos ins Repository aufnehmen:** Das widerspräche der Lizenzregel. Für eine private Instanz kann der Betreiber sie selbst ablegen.

## Begründung

Die Übersicht beantwortet die häufigste Frage („läuft alles?“) ohne Lesen. Einzelheiten braucht man nur, wenn etwas nicht stimmt oder man etwas einstellen will.

## Konsequenzen

- Jedes Quellenmodul braucht eine Zeile `summary`; der Modultest (ADR-0030) prüft das.
- Wer Logos möchte, legt sie selbst ab. Sie gehören nicht ins Repository.
