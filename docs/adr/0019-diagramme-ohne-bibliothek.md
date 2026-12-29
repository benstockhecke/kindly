# ADR-0019: Diagramme ohne fremde Bibliothek

- Status: Angenommen (2026-12-02, Ben: „Mache die Seite ‚Meine Werte‘ schön, mit Grafiken, dynamischen Elementen etc.“)
- Datum: 2026-12-02
- Baut auf: [ADR-0004](0004-laufzeit-und-werkzeuge.md) (Server-Templates), ADR-0015 (gemeinsames Modell)

## Kontext

„Meine Werte“ war eine Tabelle. Ben wünscht Grafiken und dynamische Elemente. Dabei gelten folgende Rahmenbedingungen:
- Die Seiten sind Server-Templates.
- Die CSP erlaubt nur Skripte aus eigenen Dateien, kein Skript in der Seite.
- Neue Abhängigkeiten brauchen eine Begründung und Bens Zustimmung.
- Die Daten sind klein: je Wert höchstens ein Wert pro Tag, rund 80 Werte, ein Jahr.

## Entscheidung

1. **Eigenes, kleines Skript** (`static/js/values.js`, ohne Bibliothek) zeichnet die Diagramme als SVG. Die Daten kommen als JSON-Block in die Seite (`json_script`); den führt der Browser nicht aus, daher ist er mit der CSP vereinbar.
2. **Übersicht:**
   - Kacheln je Wert mit letztem Wert, Abweichung vom eigenen Median im Zeitraum und Kleindiagramm. Über 30 Tage zeigt es die Tageswerte, über 90 Tage und ein Jahr das 7-Tage-Mittel.
   - Oben stehen die wichtigsten Werte („Auf einen Blick“), darunter die Bereiche.
   - Filter in einer Zeile: Zeitraum, Bereich, Suche. Der Zeitraum bleibt im Browser gespeichert.
3. **Einzelwert:** großes Diagramm mit Zeitraum (30/90/365 Tage, alles), Tageswerten als graue Linie, 7-Tage-Mittel in der Diagrammfarbe und Referenzbereich bei Laborwerten. Ein Fadenkreuz mit Tooltip zeigt Wert, Mittel und Datum. Die Tabelle ist aufklappbar.
4. **Gestaltung nach festen Regeln** (dataviz):
   - eine Serie in der Diagrammfarbe, Kontext in Grau;
   - Gitter als Haarlinie, Linien 2 px, Endpunkt mit Ring;
   - Texte nie in der Serienfarbe;
   - keine Wertung als gut oder schlecht (keine medizinische Bewertung), nur Pfeil und Abweichung.

   Die Diagrammfarbe `--series` (hell `#0e8a6f`, dunkel `#2ab08f`) ist mit dem Prüfskript geprüft: Helligkeit, Farbigkeit und Kontrast ≥ 3:1. Die Markenfarbe selbst war zu grau.
5. **Ohne JavaScript** zeigt die Seite alle Werte als Text, und jeder Wert verlinkt auf seine Tabelle.
6. **Eine Tagesregel für alle:** Seiten und Analyse rechnen Tageswerte mit derselben Funktion (`health/series.py`): je Tag die verlässlichste Quelle, Mengen werden addiert, sonst gemittelt. Dabei fiel auf, dass Schlafwerte (sie hängen an der Nacht-Episode) bisher auf „Meine Werte“ fehlten.

## Alternativen

- **Diagramm-Bibliothek** (z. B. uPlot, MIT; Chart.js, MIT; Apache ECharts, Apache-2.0): mehr Funktionen (Zoom, viele Serien, große Datenmengen). Kostet eine Abhängigkeit, die gepflegt werden will, und bei manchen eine Lockerung der CSP. Für Tageswerte nicht nötig.
- **Bilder auf dem Server** (z. B. matplotlib): statisch, kein Tooltip, schwerer im Dunkelmodus.
- **htmx für dynamisches Nachladen:** nicht nötig, weil alle Daten der Seite schon im Browser sind.

## Konsequenzen

- Das Skript hat rund 300 Zeilen. Änderungen an Diagrammen sind JavaScript; Claude pflegt es.
- **Auslöser, doch eine Bibliothek zu nehmen:** Minutendaten (Puls über den Tag), Zoom und Auswahl mit der Maus, mehrere Serien in einem Diagramm, Diagramme in den Analysen.
