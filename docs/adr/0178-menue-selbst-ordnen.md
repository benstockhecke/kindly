# ADR-0178: Das Menü selbst ordnen

- Status: Angenommen
- Datum: 2026-12-14

## Kontext

Die Informationsarchitektur (ADR-0167) legt fest, welche fünf Punkte in der Menüzeile stehen und welche drei unter „Mehr“. Auf Handy und Tablet zeigt die Leiste unten davon nur die ersten drei. Ben (2026-12-14): Punkte sollen zwischen Leiste und „Mehr“ getauscht werden können, und die Reihenfolge soll er selbst festlegen.

## Entscheidung

- **Eine Ordnung je Konto:** `User.nav_layout` = `{"bar": [...], "more": [...]}` mit den Schlüsseln der acht Punkte (Heute, Themen, Daten, Auswertungen, Plan, Medikamente, Unterlagen, Menschen). Leer heißt: die Ordnung aus ADR-0167.
- **Eine Liste für alle Bildschirme:** Die Zeile fasst bis zu fünf Punkte. Handy und Tablet zeigen die ersten drei in der Leiste, die übrigen führen dort die Liste unter „Mehr“ an. Wer einen Punkt in die Leiste holen will, schiebt ihn unter die ersten drei.
- **Fest bleiben:** „Eintragen“ (Mitte der Leiste), „Mehr“, darin Assistent und Einstellungen am Ende, Nachrichten im Kopf. Ein Punkt bleibt immer in der Zeile, damit sie nie leer ist.
- **Seite „Menü“** unter Einstellungen → „kindly einrichten“ (`modules:menu`): je Punkt die Knöpfe „eins nach oben“, „eins nach unten“, „Unter Mehr“ bzw. „Ins Menü“, dazu „Zurück zur üblichen Reihenfolge“. Jeder Knopf ist ein kleines Formular.
- **Logik an einer Stelle:** `modules/nav.py` (`layout`, `arrange`). Gespeichertes wird beim Lesen bereinigt: Unbekanntes fällt weg, ein später hinzugekommener Punkt steht dort, wo er üblicherweise steht. Punkte, die gerade nichts zeigen (etwa „Auswertungen“ ohne Modul), behalten ihren Platz und werden beim Verschieben übersprungen.

## Alternativen

- **Ziehen mit dem Finger (Drag and Drop):** fühlt sich direkter an, braucht aber eigenes JavaScript samt Ersatz für Tastatur und Screenreader. Knöpfe erfüllen beides ohne Skript. Ziehen kann später auf dieselben Formulare aufsetzen.
- **Zwei getrennte Ordnungen (Handy, breiter Bildschirm):** genauer, aber zwei Listen zu pflegen; die meisten nutzen ein Gerät überwiegend.
- **Mehr als drei Punkte in der Handy-Leiste:** fünf Beschriftungen teilen sich 390 px (DR-06); ein sechster Platz macht die Wörter unlesbar.
- **Speichern bei den Profildaten (Datenbank der Gesundheitsdaten):** Die Ordnung sagt nichts über Gesundheit aus und wird bei jedem Seitenaufruf gebraucht; sie liegt deshalb wie die Ansicht (einfach/ausführlich) am Konto.

## Begründung

Was jemand täglich braucht, hängt von den eigenen Themen ab: Wer Medikamente nimmt, will sie in der Leiste, wer nur misst, die Auswertungen. Eine feste Ordnung kann das nicht treffen.

## Konsequenzen

- ADR-0167 gilt weiter als Ausgangsordnung und für alles, was nicht verschiebbar ist.
- Hilfetexte und Anleitungen dürfen nicht mehr sagen, ein Punkt stehe „unter Mehr“; sie nennen den Punkt beim Namen.
- Die Ordnung steht im Datenexport des Kontos (`menu`).
- Test: `tests/test_navigation.py::test_the_person_arranges_the_menu_themselves`.

## Regulatorik

- Zweckbestimmung: unberührt (Bedienung). Medizinprodukt: nein (grün).
- Keine neuen Empfänger; ein neues Feld am Konto ohne Gesundheitsbezug. DSFA und Verarbeitungsverzeichnis bleiben.

## Nachtrag 2026-12-14: Ziehen mit dem Finger

Ben nach dem ersten Stand: „ziehen mit dem Finger“. Die Seite hat jetzt je Punkt einen Griff (`static/js/menu.js`, Pointer Events für Finger, Stift und Maus, keine Bibliothek). Beim Ziehen steht der Punkt dort, wo er landen würde; Loslassen schickt die ganze Ordnung in einem Formular (`move=order`, `nav.put`). Der Server nimmt sie nur an, wenn jeder sichtbare Punkt genau einmal vorkommt, die Zeile nicht leer und nicht zu lang ist. Die Knöpfe bleiben der Weg für Tastatur und Screenreader; ohne JavaScript bleibt der Griff verborgen.
