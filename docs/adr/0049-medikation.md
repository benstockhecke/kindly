# ADR-0049: Medikation

- Status: Angenommen (Ben 2026-12-04)
- Datum: 2026-12-04

## Kontext

Fast jede Nutzergruppe nimmt Medikamente, ob chronisch krank, psychisch belastet, in der Schwangerschaft, in den Wechseljahren oder im Alter. Ärztinnen und Ärzte wollen den aktuellen Plan und wissen, ob er eingehalten wird.

## Entscheidung

1. **Modelle** `Medication` und `MedicationEvent` (Datenbank „data“, RLS nur eigene Zeilen):
   - Name, Stärke, Dosis, Grund und Notiz sind verschlüsselt (Notizschlüssel, AAD an Person und Medikament gebunden).
   - Klartext bleiben Darreichungsform, Einnahmezeiten, „bei Bedarf“ und Zeitraum.
   - Ereignisse: genommen, nicht genommen (je Einnahmezeit) und Nebenwirkung (Stärke 0–3, Text verschlüsselt).
2. **Erinnerungen:** Jedes Medikament mit Zeiten hat eine Erinnerung der Art „medication“ (ADR-0048). Der Haken in „Heute“ trägt die Einnahme direkt als „genommen“ ein; eine eingetragene Einnahme erledigt die Erinnerung.
3. **Seite „Medikamente“** in der Mappe:
   - „Heute“ mit allen Einnahmen zum Abhaken;
   - aktuelle Medikamente mit Einnahmequote der letzten 14 Tagen und Bedarfsmedikation („jetzt genommen“, Anzahl in 30 Tagen);
   - Nebenwirkungen notieren, „nehme ich nicht mehr“ (das Ende wird gesetzt);
   - frühere Medikamente nur in der ausführlichen Ansicht.
4. **Teilen:**
   - Neuer Bereich „Medikamente (Plan, Einnahme, Nebenwirkungen)“, in der Arzt-Vorlage vorausgewählt.
   - Nur mit Konten, nicht per Gast-Link, wie Dokumente; denn die Namen werden erst für die Ansicht entschlüsselt.
   - Datenbank-Regel `shared_read` auf beiden Tabellen. Die Fachseite zeigt eine Tabelle.
5. **Export:** Der Datenexport enthält alle Medikamente mit Einträgen im Klartext.
6. **Kein medizinischer Rat:** keine Wechselwirkungsprüfung, keine Dosisvorschläge. Der Text der Seite sagt das ausdrücklich.

## Alternativen

- **Arzneimittel-Datenbank** (PZN, Wirkstoffe, Wechselwirkungen): Lizenzen (ABDA, ifap) sind teuer, und eine Wechselwirkungsprüfung wäre ein Medizinprodukt. Freitext reicht, um den Plan festzuhalten.
- **Einnahme als Rohdaten und Beobachtungen** für die Analyse: Das kommt mit den Selbstversuchen (N-of-1), wo „genommen ja/nein“ als Merkmal sinnvoll wird.
- **Bundeseinheitlicher Medikationsplan** (BMP, Barcode): Import und Druck sind möglich, brauchen aber die Spezifikation und einen Barcode-Leser. Das ist eine spätere Option.

## Konsequenzen

- Der Notfallpass und der Mitbringbogen nutzen diese Liste.
- Die Einnahmequote zählt nur, was abgehakt wurde. Sie sagt nichts darüber, was wirklich genommen wurde. Die Fachseite weist darauf hin.

## Nachtrag 2026-12-14: zurücknehmen und vergangene Tage

Ben: versehentlich auf „Genommen“ getippt, ohne Möglichkeit, das rückgängig zu machen; außerdem Einnahmen für vergangene Tage eintragen und Einträge entfernen.

- Jede Antwort einer geplanten Einnahme lässt sich zurücknehmen („Rückgängig“): Sie ist dann wieder offen, ihr Wert im gemeinsamen Modell (`kindly:med.taken`) geht mit.
- Der Plan zum Abhaken zeigt heute oder einen der letzten 30 Tage (`?day=`, Tag davor/danach, Datumsfeld); nie die Zukunft. Der Server prüft die Grenze.
- Bei Bedarf: An einem vergangenen Tag lässt sich eine Einnahme nachtragen (ohne Uhrzeit), und jede Einnahme bei Bedarf des gezeigten Tages lässt sich entfernen.

## Nachtrag 2026-12-15: „gilt als genommen“ und das Widget „Medikamente heute“

Anforderung: „immer genommen, solange nichts anderes gesagt wird“, für Medikamente und Nahrungsergänzung, deren Einnahme ohne Probleme läuft. Gesagt wird dann nur, wenn eine vergessen wurde. Dazu ein Widget, um geplante Einnahmen (nicht bei Bedarf) schnell abzuhaken.

- **Je Medikament einschaltbar** („Gilt als genommen, solange ich nichts anderes sage“), nicht bei „nur bei Bedarf“.
- **Wie:** Der Hausmeister-Dienst trägt alle paar Minuten jede geplante Einnahme, deren Zeit vorbei ist, als „genommen“ ein, in der Zeitzone der Person. Eine Antwort der Person ersetzt er nie. Erst ab dem Tag des Einschaltens (`assumed_from`), höchstens 30 Tage zurück, nie eine Zeit, die noch kommt.
- **Ehrlich gekennzeichnet:** Der Eintrag trägt `assumed` (in `MedicationEvent` und im Rohdatensatz). Die Seite zeigt „gilt als genommen“ und bietet nur „Vergessen“ an. Bestätigt die Person „Genommen“, ist der Eintrag ihrer. „Rückgängig“ auf „Vergessen“ führt zurück zu „gilt als genommen“.
- **Alternative verworfen:** „genommen“ erst beim Lesen ausrechnen, ohne Eintrag. Dann müssten Treue, gemeinsames Modell, Analysen und Freigaben je eine Sonderregel kennen; mit echten, gekennzeichneten Einträgen bleibt alles wie bei einer Antwort der Person.
- **Widget „Medikamente heute“** (`meds_today`): die geplanten Einnahmen von heute mit großem Haken, „Nicht genommen“ und „Rückgängig“; Nahrungsergänzung gekennzeichnet; was noch nicht dran ist, blass. Die Antworten gehen an dieselbe API wie die Seite.

