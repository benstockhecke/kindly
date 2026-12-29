# ADR-0007: Gemeinsames Datenmodell über allen Quellen

- Status: Angenommen (2026-12-01, Ben)
- Datum: 2026-12-01

## Kontext

Baustein 1 speichert, was eine Quelle liefert, unverändert als Rohdaten (`raw_record`, ADR-0005). Damit lassen sich Daten weder über Quellen hinweg auswerten noch vergleichen. Dafür braucht es eine zweite Schicht: ein **gemeinsames Modell**, in das jede Quelle übersetzt wird.

Anforderungen von Ben (2026-12-01):
- **Offenheit:** Das Modell soll möglichst offen und erweiterbar sein, nicht an einzelnen Produkten oder an Sport hängen.
- **Genannte Datenarten:**
  - Training und Fitness
  - Laborbefunde
  - Ernährung
  - Stimmungs- und Anspannungstagebücher
  - Habit-Tracker
  - Tagebücher in Fließtext
  - „und so weiter“

Die Quellen unterscheiden sich darin, **wie** Daten hereinkommen, nicht nur darin, was sie liefern:

| Eingang | Beispiele | Heute unterstützt? |
|---|---|---|
| Abruf über eine API | Fitness-, Schlaf- und Ernährungs-Apps, Messgeräte | ja (Adapter, Worker, `sync_state`) |
| Datei | Laborbefund als PDF, CSV-Export, FHIR-Export, Foto | nein |
| Eingabe in kindly | Stimmung, Anspannung, Habits, Tagebuch, Werte vom Papierbefund | nein |

## Entscheidung (vorgeschlagen)

### 1. Drei Schichten, eine Richtung

```
Eingang                    Rohdaten                      Gemeinsames Modell          Sichten
API-Abruf   ─┐
Datei       ─┼──▶  raw_record / raw_file  ──Mapper──▶  Messwert, Episode, …  ──▶  Vorrang, Verknüpfung,
Eingabe     ─┘     (unverändert, mit Herkunft)         (je Quelle ein Eintrag)      Auswertungen
```

- **Alles geht durch die Rohdaten, auch Eingaben in kindly.** Ein Tagebucheintrag wird erst als Rohdatensatz der Quelle `kindly` gespeichert, dann übersetzt. So gibt es nur einen Weg in das Modell und eine einzige Logik für Export, Löschung und Neuberechnung.
- **Rohdaten bekommen Dateien dazu** (`raw_file`): verschlüsselt abgelegt, mit Prüfsumme, Herkunft und Bezug zum Nutzer. Das Wie (Datenbank oder Objektspeicher) ist eine eigene Entscheidung, sobald die erste Datei-Quelle kommt.
- **Mapper** übersetzen Rohdaten ins gemeinsame Modell, je Quelle und Datenart einer. Sie sind versioniert und deterministisch. Das gemeinsame Modell lässt sich deshalb jederzeit vollständig aus den Rohdaten neu berechnen. Ändert oder löscht eine Quelle einen Rohdatensatz, werden die abgeleiteten Einträge neu berechnet bzw. gelöscht.
- **Jeder Eintrag im Modell verweist auf seinen Rohdatensatz** (Herkunft). Die Herkunft kann nie verloren gehen.

### 2. Wenige allgemeine Formen, angelehnt an FHIR

Das Modell kennt keine Tabellen je Thema („Workout“, „Laborwert“), sondern wenige allgemeine Formen. Die Begriffe stammen aus FHIR, dem internationalen Standard für Gesundheitsdaten. Wir übernehmen Begriffe und Codes, nicht den ganzen Standard und keinen FHIR-Server.

| Form | FHIR-Vorbild | Was sie ist |
|---|---|---|
| **Messwert** | Observation | Eine Größe mit Wert zu einem Zeitpunkt oder Zeitraum. Der Wert ist eine Zahl mit Einheit, ein Code, Ja/Nein, eine Skalenstufe oder ein kurzer Text. |
| **Episode** | Encounter / Procedure | Etwas mit Anfang und Ende, das weitere Einträge enthält: ein Training, eine Mahlzeit, eine Nacht Schlaf, ein Arztbesuch. |
| **Zustand** | Condition, MedicationStatement, AllergyIntolerance | Etwas, das eine Zeit lang gilt: eine Diagnose, ein Medikationsplan, eine Allergie. |
| **Vorhaben** | Goal, CarePlan | Etwas, das man sich vornimmt, mit Rhythmus und Ziel: ein Habit, ein Trainingsplan, ein Ernährungsziel. |
| **Notiz** | (Composition, vereinfacht) | Freier Text mit Zeitpunkt, z. B. ein Tagebucheintrag. Kann Messwerte enthalten oder auf sie verweisen. |
| **Dokument** | DocumentReference, DiagnosticReport | Eine Datei aus den Rohdaten mit den Werten, die daraus gelesen wurden, z. B. ein Laborbefund mit seinen Laborwerten. |

Zeitreihen mit sehr vielen Punkten (Puls je Sekunde, Glukose alle 5 Minuten) sind fachlich Messwerte. Technisch bekommen sie später vielleicht eine eigene Ablage. Das ist eine Optimierung, kein anderes Modell.

### 3. Ein Katalog der Größen statt fester Spalten

Was ein Messwert bedeutet, steht nicht im Tabellenschema, sondern in einem **Katalog** (FHIR: ObservationDefinition, Questionnaire). Jeder Katalogeintrag beschreibt:

- **Code:**
  - wenn möglich aus einem Standard (LOINC für Labor- und Vitalwerte, SNOMED CT für Befunde, ATC für Wirkstoffe, UCUM für Einheiten);
  - sonst aus einem eigenen Codesystem `kindly`;
  - für selbst angelegte Größen aus einem Codesystem je Nutzer.
- **Werttyp und Einheit:** Zahl mit Einheit, Skala, Ja/Nein, Code, Text.
- **Bei Skalen:** Spannweite und Beschriftung, z. B. Anspannung 0–10 oder Stimmung von „sehr schlecht“ bis „sehr gut“.
- **Bei Fragebögen:** welche Größen zusammen abgefragt werden, z. B. „Abendtagebuch: Stimmung, Anspannung, Schlafqualität, Notiz“.

**Neue Arten von Daten brauchen damit keine neue Tabelle und keine Migration,** nur neue Katalogeinträge. Nutzer können sich selbst Größen und Fragebögen anlegen, etwa ein eigenes Anspannungstagebuch oder einen neuen Habit.

### 4. Die genannten Datenarten im Modell

| Datenart | Abbildung |
|---|---|
| Training | Episode „Training“; darin Messwerte (Sätze, Gewicht, Wiederholungen, Puls); Übung als Code |
| Laborbefund | Nur die Werte, keine eingescannten Befunde (Ben, ADR-0008): Messwerte (LOINC, Wert, Einheit, Referenzbereich, Kennzeichen „auffällig“); Zeitpunkt = Probenentnahme, nicht Befunddatum |
| Ernährung | Episode „Mahlzeit“; darin Lebensmittel mit Menge; Nährwerte als Messwerte, je Lebensmittel und als Summe |
| Stimmung, Anspannung | Messwerte auf einer Skala aus dem Katalog, oft gemeinsam über einen Fragebogen erfasst |
| Habit-Tracker | Vorhaben (Habit mit Rhythmus und Ziel); jedes Abhaken ist ein Messwert „erledigt / Menge“, der auf das Vorhaben verweist |
| Fließtext-Tagebuch | Notiz; spätere Auswertung des Textes (Stichworte, Stimmung) ergibt abgeleitete Messwerte mit Herkunft „berechnet“ |

### 5. Herkunft, Vorrang und Doppelte

- **Herkunftsart an jedem Eintrag:**
  - Labor
  - geeichtes Messgerät
  - Wearable
  - Schätzung oder Berechnung
  - Selbstangabe
- **Pro Quelle ein Eintrag.** Das Modell führt nie still zusammen.
- **Darüber eine eigene Ebene für Verknüpfung und Vorrang:**
  - **Doppelte:** Gleicher Code, überlappende Zeit und ähnlicher Wert bei verschiedenen Quellen ergeben eine Verknüpfung „vermutlich dasselbe“.
  - **Vorrang:** Er gilt je Größe und folgt zunächst der Herkunftsart, der Nutzer kann ihn überstimmen.
  - **Korrekturen:** Eine falsche Verknüpfung wird gelöst, ohne Daten zu ändern.

### 6. Bereiche als Merkmal, nicht als Tabelle

Gesundheit, Sport, Ernährung, Gewohnheiten, Psyche usw. sind **Bereiche**. Sie hängen an der Größe im Katalog, und eine Größe kann zu mehreren Bereichen gehören. Körpergewicht etwa zählt zu Gesundheit und zu Sport. Bereiche dienen zum Filtern und zum Gliedern der Oberfläche. Später sind sie die Grundlage für Freigaben („nur Sport mit dem Trainer teilen“) und für Schutzstufen. Ändert sich die Einteilung, ändert sich nur der Katalog. Daten ziehen nie um.

### 7. Detailtabellen nur bei echter Eigenstruktur

Wo ein Thema eine feste innere Struktur hat, bekommt es eine Detailtabelle mit genauen Spalten und Prüfungen in der Datenbank. Beispiele: Sätze eines Trainings (Wiederholungen ganzzahlig, ≥ 0), Lebensmittel einer Mahlzeit, Referenzbereich eines Laborwerts. Die Detailtabelle hängt am allgemeinen Eintrag und ersetzt ihn nicht.

### 8. Lesbare Sichten pro Quelle

Um quellenweise zu sehen, was da ist, legen wir **Sichten (Views) über den Rohdaten** an, z. B. `hevy_workout` mit Titel, Start und Zahl der Übungen als Spalten. Sichten kosten kaum etwas. Ändert eine Quelle ihr Format, wird die Sicht angepasst, Daten müssen nicht migriert werden.

### 9. Änderungen an einer Quelle

- **Format ändert sich:** Die Rohdaten nehmen jedes Format unverändert auf. Angepasst werden nur der Mapper (neue Version) und gegebenenfalls die Sicht. Danach wird das gemeinsame Modell aus den Rohdaten neu berechnet.
- **Mapper hält nicht Schritt:** Er meldet unbekannte oder fehlende Felder als Warnung im Importlauf, statt sie still zu übergehen. Das Original bleibt in den Rohdaten, es geht nichts verloren.
- **Bedeutung ändert sich** (z. B. Pfund statt Kilogramm, anderes Zeitformat): Das ist der kritische Fall, weil die Struktur gleich bleibt. Dagegen helfen Strukturprüfungen gegen die laufende Schnittstelle (wie `probe_hevy`) und Plausibilitätsregeln im Katalog, etwa ein erwarteter Wertebereich je Größe.

## Alternativen

| Alternative | Warum nicht |
|---|---|
| **Eigene Tabellen je Themenbereich** (Training, Labor, Ernährung …) | Am schnellsten für die ersten zwei Themen. Die Grenzen sind aber unscharf: Gewicht, Schlaf oder Alkohol gehören zu mehreren Bereichen. Jede weitere Datenart braucht Schema, Migration und eigene Auswertungslogik. Übergreifende Fragen wie „Stimmung an Tagen mit Training“ werden Sonderfälle. Widerspricht „offen und erweiterbar“. Den berechtigten Kern (genaue Spalten, Gliederung) decken die Abschnitte 6 und 7 ab. |
| **Eigene Tabellen je Quelle, Vereinheitlichung erst beim Lesen** (Sichten mit `UNION` über alle Quellen) | Jede Quelle wird genau abgebildet, und neue Quellen sind in sich abgeschlossen. Die Übersetzung in eine gemeinsame Sprache (Einheit, Bedeutung, Zeitbezug) braucht es trotzdem, nur steckt sie dann in jeder Sicht statt einmal im Mapper. Jede neue Quelle ändert alle betroffenen Sichten. Jede Formatänderung einer Quelle wird eine Migration. Eine Kategorie je Eintrag reicht zum Zusammenrechnen nicht; dafür braucht es einen Code für die Größe. Die genaue Abbildung je Quelle leisten bereits die Rohdaten, die Übersicht die Sichten aus Abschnitt 8. |
| **Alles als freies JSON ohne Katalog** | Maximal flexibel beim Speichern, aber ohne gemeinsame Bedeutung. Keiner weiß, ob `weight` und `body_mass` dasselbe sind. Auswertungen müssten jede Quelle kennen. |
| **FHIR-Server** (z. B. HAPI FHIR, Apache-2.0, Java) | Standard pur. Aber ein weiterer großer Dienst in fremder Technik, und FHIR ist für klinische Abläufe gebaut. Tagebücher, Habits und Ernährung passen nur umständlich hinein. Nachteile wie bei ADR-0003, Option 2. Ein FHIR-**Export** bleibt mit dem gewählten Modell trotzdem möglich. |
| **openEHR** | Sehr ausdrucksstark (Archetypen), aber komplex, mit kleinerem Ökosystem und hoher Einarbeitung. Für ein Projekt dieser Größe zu schwer. |
| **Ein Messwert-Modell ohne Episoden** | Einfacher. Ein Training mit Übungen und Sätzen oder eine Mahlzeit mit Lebensmitteln verliert dann aber seine Struktur. |

## Begründung

Bens Maßstab (2026-12-01): flexibel bleiben bei der Art der Quellen, bei der Art der Daten und bei Änderungen einer Quelle.

- **Neue Arten von Quellen:** Drei Eingänge münden in dieselben Rohdaten. Eine neue Quelle bringt nur Adapter bzw. Parser und Mapper mit.
- **Neue Arten von Daten:** Offenheit entsteht durch Daten statt durch Schema. Neue Datenarten kommen über den Katalog und einen Mapper dazu, nicht über neue Tabellen.
- **Änderungen einer Quelle:** Das JSON-Rohformat braucht keine Migration. Es werden nur der Mapper angepasst und das Modell neu berechnet (Abschnitt 9).
- **Standardcodes** machen Werte aus verschiedenen Quellen vergleichbar. Sie halten auch den späteren Austausch mit Ärzten, Kliniken und der ePA offen.
- **Die FHIR-Begriffe** sind durchdacht und gut dokumentiert. Wir müssen keine eigene Begriffswelt erfinden.
- **Der Umweg über die Rohdaten** hält alles nachvollziehbar und neu berechenbar. Das ist das Prinzip aus ADR-0005, das jetzt auch für Dateien und Eingaben gilt.

## Konsequenzen

- **Neue Rohdatenart:** Dateien und Eingaben in kindly werden Rohdaten. Für Dateien braucht es Ablage, Verschlüsselung und Größenlimits. Das wird ein eigener ADR, wenn die erste Datei-Quelle kommt.
- **Codes finden:** Für jede Quelle muss man die passenden Codes heraussuchen. LOINC ist frei nutzbar (eigene Lizenz, Nennung nötig). SNOMED CT ist in Deutschland über die nationale Lizenz frei, aber nur unter Bedingungen. Das prüfen wir, bevor wir es einsetzen.
- **Abfragen werden allgemeiner,** also etwas umständlicher: „alle Messwerte mit Code X“ statt einer eigenen Tabelle „Gewicht“. Für häufige Auswertungen können wir später Sichten oder vorberechnete Tabellen anlegen.
- **Freitext ist besonders heikel.**
  - Tagebücher enthalten oft die sensibelsten Daten überhaupt.
  - Zusätzlicher Schutz und Volltextsuche sind eigene Entscheidungen, etwa eine Verschlüsselung je Nutzer.
  - Eine automatische Auswertung mit einem externen Dienst, etwa einer KI, darf es nur mit ausdrücklicher Zustimmung geben.
- **Laborbefunde aus PDFs auslesen** ist ein eigenes Thema: zuerst abtippen mit Unterstützung, später vielleicht automatisch. Ein externer Dienst wäre auch hier eine Datenschutzentscheidung.
- **Lebensmitteldatenbanken** (z. B. Open Food Facts) haben eigene Datenlizenzen (ODbL). Wir prüfen sie, wenn Ernährung konkret wird.
- **Umfang:** Das gemeinsame Modell gehört zu Baustein 2. Am Code von Baustein 1 ändert dieser ADR nichts.

## Entscheidungen von Ben (2026-12-01)

1. **Die sechs Formen** sind als Grundgerüst angenommen. Tabellen je Thema und je Quelle wurden geprüft und verworfen; ihr berechtigter Kern ist in den Abschnitten 6 bis 8 aufgenommen.
2. **Eigene Größen und Fragebögen durch Nutzer: vorerst nicht.** Den Katalog pflegt der Admin. Das Modell bleibt so gebaut, dass Nutzer-Codesysteme später ohne Umbau dazukommen können (Abschnitt 3).
3. **Fließtext wird zusätzlich verschlüsselt.** Wie (Schlüssel je Nutzer, wo die Schlüssel liegen, was bei Passwortverlust passiert, ob und wie Suche möglich bleibt), klärt ein eigener ADR, bevor die erste Freitext-Quelle gebaut wird.
