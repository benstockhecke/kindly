# ADR-0187: Diagramme im Chat, Modell und Denktiefe, Vorschläge mit Abbrechen

- Status: Angenommen
- Datum: 2026-12-15

## Kontext

Ben, 2026-12-15:
- „der Assistent denkt gefühlt immer sehr lange nach. ich möchte das genutzte Modell und die Intensität des Nachdenkens anpassen können“, und später: „detaillierter“.
- „ich will, dass der Assistent mir anbietet den Termin zu löschen und ich das quasi im chat via eingebetteten button bestätigen oder abbrechen kann.“
- „allgemein soll der Assistent erweiterte Möglichkeiten im chat haben. also Diagramme einbetten können, oder aber auch Ausschnitte“. Ausschnitte heißt: ein Bereich eines Diagramms, genauer betrachtet. Dazu: „die LLM soll die gleichen Freiheiten haben wie ich unter Analyse, allerdings natürlich nur für freigegebene Dinge“, im Chatfenster wichtiger, im Widget auch.

kindly gab bisher keine Denktiefe mit. Sonnet 5.5 denkt dann auf seiner Stufe „hoch“, daher die Pausen.

## Entscheidung

1. **Diagramme:** Der Assistent bekommt `show_chart` und `list_chart_values` (`assistant/charts.py`). Er sagt nur, *was* zu sehen sein soll, in den Begriffen der Arbeitsfläche (`analysis/boards.py`), und hat damit dieselben Freiheiten wie die Person:
   - Art des Diagramms, bis zu vier Werte
   - bis zu vier Zeiträume nebeneinander; ein eigener Zeitraum ist der Ausschnitt
   - Filter nach Tagen, Gruppen, Glättung, Versatz

   Den Wunsch prüft kindly wie eine Arbeitsfläche (`boards.clean`), liest die Zahlen selbst und rechnet (`boards.compute`). Erlaubt sind nur Werte mit Daten aus freigegebenen Bereichen, nach derselben Regel wie bei `get_values` und `get_analyses`. Zurück an das Modell gehen die Kennzahlen unter dem Diagramm, nie die einzelnen Tage. Höchstens drei Diagramme je Antwort. Gespeichert wird das Diagramm verschlüsselt mit der Antwort. Gezeichnet wird es von der Diagramm-Bibliothek der Seite (`boardcharts.js`), im Chatfenster und im Widget (`ui/Chart.tsx`).
2. **Modell und Denktiefe:** In den Einstellungen stehen alle Modelle des Anbieters (Claude Haiku, Sonnet und Opus 5.5) und fünf Stufen der Denktiefe (`output_config.effort`, bei OpenAI `reasoning.effort` mit drei Stufen). Ohne Wahl gilt „mittel“. `max_tokens` beträgt 16000, weil das Nachdenken mitzählt.
3. **Vorschläge:** Neu ist der Vorschlag `propose_removal`: löschbare Termine ab heute, die Wege hin und zurück gehen mit. Jeder Vorschlag im Chat hat jetzt neben dem Bestätigen auch „Abbrechen“ (`/assistant/message/<id>/decline/`). Ein abgebrochener Vorschlag lässt sich nicht mehr bestätigen.

## Alternativen

- **Das Modell liefert die Zahlen oder ein fertiges Diagramm (etwa SVG oder eine Diagramm-Beschreibung mit Daten):** Das wäre freier. Aber das Modell könnte Zahlen erfinden oder verfälschen, und ein von außen kommendes Bild bräuchte eigene Prüfungen gegen eingeschleusten Inhalt (ADR-0085). Abgelehnt.
- **Nur feste Diagramme (Verlauf eines Werts):** Das ist einfacher, erfüllt aber nicht Bens Wunsch nach denselben Freiheiten wie unter „Analyse“.
- **Denktiefe ohne Wahl fest auf „niedrig“:** Das wäre schneller, aber schlechter bei Fragen über viele Werte. Ben will selbst wählen.

## Begründung

Eine Rechen- und Zeichenstelle für alle Diagramme. Was der Chat zeigt, sieht genauso aus und stimmt genauso wie in „Analyse“. Das Modell steuert nur, es liefert nichts, was gezeichnet wird.

## Konsequenzen

- Der Assistent kann nur zeigen, was die Arbeitsfläche kann. Neue Diagrammarten kommen in `boards.py` dazu und stehen dann beiden zur Verfügung.
- Ein Diagramm ist ein Stand zum Zeitpunkt der Antwort. Es wird nicht neu gerechnet, wenn Daten nachkommen.
- Jeder Vorschlag mit Knopf braucht künftig auch das Abbrechen.

## Regulatorik

- Zweckbestimmung: unverändert. Es werden eigene Werte gezeigt, ohne Bewertung über die Sätze der Analysen hinaus.
- Medizinprodukt: grün, wie die Arbeitsfläche.
- Neue Empfänger: keine. An den Anbieter gehen nur Kennzahlen freigegebener Werte, wie schon bei `get_values`.
- DSFA und Verarbeitungsverzeichnis: keine Änderung.
