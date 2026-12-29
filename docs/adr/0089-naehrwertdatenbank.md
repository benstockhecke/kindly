# ADR-0089: Eigene Nährwert-Datenbank aus BLS und Ciqual, geschätzte Nährstoffe je Tag

- Status: Angenommen
- Datum: 2026-12-07

## Kontext

Bisher kamen aus fddb und YAZIO nur acht Werte: Energie, Fett, Kohlenhydrate, Zucker, Eiweiß, Ballaststoffe, Alkohol und Salz. Vitamine und Mineralstoffe fehlten ganz. Ben: Nährwerte sollen angereichert werden, etwa wenn dort Zitrone steht, zitronenspezifische Werte aber nicht gepflegt sind. Seine Vorgaben:
- **Nährstoffe:** alle verfügbaren. Die Empfehlungen der DGE bleiben bewusst außen vor („nur Theorien, die keine Einzelfälle berücksichtigen“).
- **Quellen:** BLS zuerst, Ciqual als Rückfall. Das Lizenzthema kommt später.
- **Eigene, allgemeine Datenbank:** Nährwerte kommen in eine eigene Datenbank, die vorrangig gefragt wird, um künftig externe Abfragen zu sparen.
- **Rest:** nach Claudes Empfehlung.

## Entscheidung

### Die Tabellen

- **BLS 4.0** (Bundeslebensmittelschlüssel, Max Rubner-Institut, Dezember 2025):
  - 7.140 Lebensmittel mit deutschen und englischen Namen, 138 Nährstoffe je 100 g.
  - Laut FAQ auf blsdb.de „kostenfrei und ohne Lizenzbarrieren“, ausdrücklich auch für App-Entwicklung.
  - Die Dateien hat Ben bereitgestellt, weil OpenAgrar automatische Downloads sperrt.
- **Ciqual 2025** (ANSES, November 2025, Lizenz Etalab 2.0):
  - 3.484 Lebensmittel mit französischen und englischen Namen.
  - Die Nährstoffe werden über ihre INFOODS-Kürzel auf die BLS-Schlüssel abgebildet, die Einheiten umgerechnet (Mangan, Kupfer, Vitamin B6).
  - Drei Nährstoffe, die BLS nicht führt, bekommen eigene Schlüssel: Selen, Vitamin A als RAE, Folat als DFE.
  - Etalab verlangt die Quellenangabe, sie steht unter jeder Anzeige.
- **Werte unter der Nachweis- oder Bestimmungsgrenze** und Spuren zählen als 0. Fehlende Werte bleiben leer.

### Eigene Datenbank (App `nutrition`)

- **Aufbereitung:** `nutrition/build.py` (reines Python, ohne Django) macht aus den veröffentlichten Dateien drei kompakte Dateien in `nutrition/data/`, zusammen 3 MB.
  - Migration 0002 lädt sie in die Tabelle `nutrition_food`.
  - Nach einem Update der Quellen: Dateien neu bauen, `manage.py load_foods`.
- **Namensverzeichnis** (`nutrition_food_name`): Jeder Name aus einem Ernährungstagebuch steht dort einmal, normalisiert, mit dem Lebensmittel, für das er steht. Gemeinsam für alle, ohne Personenbezug. Jeder Name wird nur einmal überhaupt nachgeschlagen.
- **Offene Arbeit** (`nutrition_pending`): Die einzige personenbezogene Tabelle, mit Row-Level Security. Sie enthält nur „diese Person hat Namen, die noch niemand angesehen hat“, keinen Namen.

### Zuordnen

1. **Das Verzeichnis zuerst.**
2. **Im Code:**
   - Der Name gleicht einem BLS-Namen, auch zusammengeschrieben („Haferflocken“ = „Hafer Flocken“).
   - Oder ein BLS-Name fügt nur Wörter wie „roh“ oder „frisch“ hinzu („Zitrone“ → „Zitrone roh“).
3. **Sonst ein abgeschottetes kleines Modell**, nach demselben Muster wie die Prüfer in ADR-0087:
   - Es sieht nur den Namen und eine nummerierte Liste von 15 möglichen Lebensmitteln und antwortet nur mit einer Nummer oder „keins“. Der Code prüft die Nummer.
   - Ein präparierter Name kann deshalb höchstens eine falsche Zuordnung bewirken, sonst nichts.
   - Passt kein BLS-Lebensmittel, nennt das Modell englische Begriffe. kindly sucht damit in Ciqual, und das Modell wählt dort.
4. **Wo das Modell läuft:** im Assistent-Prozess, etwa einmal pro Minute, für Personen mit offener Arbeit.
   - Es nutzt den Schlüssel dieser Person, bis kindly einen eigenen hat.
   - Höchstens 20 Modellaufrufe je Person und Durchgang.
   - Ohne Schlüssel bleiben schwierige Namen offen, bis jemand mit Schlüssel sie braucht. Was der Code zuordnet, kommt immer ins Verzeichnis.

### Schätzen (`nutrition/estimate.py`)

- **Menge:**
  - aus dem Eintrag selbst („150 g“, „1 Stück (120 g)“, „0,25 l“);
  - sonst aus der Energie: kcal des Eintrags geteilt durch kcal je 100 g des Lebensmittels;
  - bei fast kalorienfreien Lebensmitteln ohne Mengenangabe keine Schätzung.
- **Werte des Tagebuchs gehen vor:** Energie, Fett, Kohlenhydrate, Eiweiß, Zucker, Ballaststoffe, Alkohol und Salz werden nicht neu geschätzt.
- **Berechnung beim Anzeigen**, aus Tagebuch und Verzeichnis. Eine bessere Zuordnung verbessert also sofort alle Tage.
- **Abdeckung:** Je Tag steht, für welchen Anteil der Energie eine Zuordnung gelang.

### Anzeige

- **Mahlzeiten-Seite:** Abschnitt „Nährstoffe (geschätzt)“ mit allen Nährstoffen, gruppiert.
  - Wasserlösliche und fettlösliche Vitamine sowie Mineralstoffe und Spurenelemente stehen zuerst und offen. Der Rest ist zugeklappt.
  - Wasser und Rohasche werden nicht gezeigt.
  - Große Zahlen in der nächsten Einheit (1.371 µg → 1,37 mg).
  - Aufklappbar: welcher Eintrag welchem Lebensmittel mit wie viel Gramm zugeordnet wurde.
  - Quellenangabe und „Schätzungen, keine Messungen“.
- **Assistent**, nur mit freigegebenem Bereich Ernährung:
  - `get_nutrients(days)`: Mittel je Tag mit Abdeckung;
  - `get_meals`: zusätzlich die Schätzung des Tages.
  - Er sieht nur Nährstoffnamen und Zahlen, keine Zuordnungsnamen.
- **Noch nicht im Verlauf:** Dafür bräuchte jeder der 141 Nährstoffe einen eigenen Wert im Katalog. Das kommt, wenn klar ist, welche Nährstoffe jemand über die Zeit sehen will.

## Alternativen

- **Nur die Grundwerte auffüllen:** Ben wollte alle Nährstoffe.
- **Online-Abfragen statt eigener Datenbank:** Ben wollte ausdrücklich eine eigene Datenbank. Außerdem bleibt die Web-Anwendung ohne Internet.
- **Open Food Facts:** Fertigprodukte per Barcode, aber Mikronährstoffe lückenhaft. Die Lizenz ODbL verlangt, dass eine weitergegebene Datenbank unter derselben Lizenz bleibt.
- **Zuordnen nur im Code:** Damit wäre Ciqual ohne deutsche Namen nutzlos.

## Folgen

- **Daten:** 3 MB im Repository, knapp 11.000 Zeilen in der Datenbank. Die erste Migration lädt sie, auch in der Testdatenbank.
- **Lizenzen vor einer Vermarktung:** Die BLS-Bedingungen im Wortlaut prüfen. Ciqual: Etalab 2.0, Quellenangabe vorhanden.
- **Genauigkeit:**
  - Eine Zitrone aus der Tabelle ist nicht die gegessene Zitrone.
  - Die Menge ist teils aus der Energie geschätzt.
  - Fertigprodukte lassen sich nur ungefähr zuordnen.
  - Gegen Missverständnisse helfen die Abdeckung, die Liste der Zuordnungen und „Schätzungen, keine Messungen“.
- **Ungetestet gegen echte Anbieter:** Das Modell zum Zuordnen ist in den Tests nachgebaut. Die Tabellen dagegen sind die echten.
