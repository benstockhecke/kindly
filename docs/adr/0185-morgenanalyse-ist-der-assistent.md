# ADR-0185: Die Morgenanalyse ist der Assistent selbst

- Status: Angenommen (ändert ADR-0172 im Punkt „Bereiche“)
- Datum: 2026-12-14

## Kontext

Die Morgenanalyse (ADR-0172) lief bisher als eigener, schmaler Durchgang: nur Alltagsbereiche plus Termine und Aufgaben, ohne Chatverlauf, ohne Karte von kindly (ADR-0181), ohne Recherche. Grund war, dass eine ungefragte tägliche Auswertung von Vitalwerten kindly näher an ein Überwachungsprodukt rückt. Folge: Die Analyse wusste nichts von dem, was im Chat besprochen wurde, und sah Puls, HRV oder Krankheitsnotizen nur zufällig über Gedächtnis oder Übersicht.

Ben (2026-12-14): „Die kann ruhig Vitalwerte haben. Im Grunde genommen möchte ich den Assistenten als Entität behandeln, die die Analyse übernimmt, also wie wenn ich dem Assistenten im Chat sagen würde: Führe eine solche Analyse jetzt durch.“

## Entscheidung

- Die Morgenanalyse bekommt **denselben Kontext wie eine Antwort im Chat:** alle Bereiche, die die Person dem Assistenten erlaubt, Chatverlauf und dessen Zusammenfassung (ADR-0183), Gedächtnis, Übersicht (ADR-0180), Fähigkeiten und Karte von kindly (ADR-0181), Recherche.
- Der Auftrag kommt **als Bitte der Person am Ende des Gesprächs** („Die Person bittet dich jetzt um die Morgenanalyse“); steht im Chat noch eine unbeantwortete Frage, wird beides eine Nachricht.
- Das Ergebnis landet wie bisher im Widget „Empfehlungen“, nicht im Chat.
- Die **tägliche Bemerkung** bleibt bei den Alltagsbereichen (ADR-0106, R-04): Sie ist eine ungefragte Zeile auf der Startseite, keine Analyse.
- Der Systemtext nennt jetzt die Bereiche, die der Durchgang wirklich liest (bei der Bemerkung weniger als erlaubt).

## Alternativen

- **Beim schmalen Durchgang bleiben und nur die Umstände (ADR-0179) mitgeben:** billiger und vorsichtiger, aber eben nicht „der Assistent“; Besprochenes und Vitalwerte fehlen weiter.
- **Die Analyse als Nachricht in den Chat schreiben:** wäre noch näher an „wie im Chat“, würde den Chat aber jeden Morgen füllen. Verworfen; das Widget bleibt der Ort.

## Begründung

Bens Bild: ein Assistent, nicht zwei. Was er im Chat weiß, weiß er auch morgens; was er morgens empfiehlt, sieht er im Chat über die Übersicht.

## Konsequenzen

- Teurer je Analyse: Karte von kindly (rund 16.000 Zeichen, zwischengespeichert), Chatverlauf und mehr Werkzeugaufrufe. Höchstens drei Analysen am Tag (unverändert).
- Die Empfehlungen können sich auf Vitalwerte, Stimmung, Medikamente und Laborwerte stützen, soweit die Person diese Bereiche freigibt.
- ADR-0172, Abschnitt „Alle Bereiche lesen … Verworfen“, gilt nicht mehr.

## Regulatorik

- Eine ungefragte tägliche Auswertung von Vitalwerten mit persönlichen Empfehlungen ist für die MDR-Einordnung (Software als Medizinprodukt) deutlich relevanter als zuvor. Bens bewusste Entscheidung für die Phase der persönlichen Nutzung und geschlossenen Beta (siehe ADR-0144 zur Freiheit des Assistenten). **Vor einer breiteren Öffnung neu bewerten:** MDR-Klassifizierung, AI-Act-Transparenz, DSFA.
- Datenschutz: keine neuen Daten und kein neuer Empfänger; die Person bestimmt weiter je Bereich, was der Assistent sieht.
