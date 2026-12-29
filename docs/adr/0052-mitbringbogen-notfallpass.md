# ADR-0052: Mitbringbogen und Notfallpass

- Status: Angenommen (Ben 2026-12-04)
- Datum: 2026-12-04

## Kontext

Vor einem Arzttermin sucht man Werte, Medikamente und Fragen zusammen. Im Notfall müssen Helfende schnell Allergien, Erkrankungen, Medikamente und Kontakte finden.

## Entscheidung

1. **Mitbringbogen** (Mappe, `/folder/report/`): eine druckbare Seite über 14, 30, 90 oder 180 Tage. Sie enthält:
   - die **eigenen Fragen** (verschlüsselt, werden gesammelt);
   - die **Medikamente** (aus ADR-0049);
   - **Werte im Zeitraum** gegen den gleich langen Zeitraum davor: Mittel, Spanne, letzter Wert, Zahl der Tage. Das sind Gewicht, Blutdruck, Ruhepuls, HRV, Schlafdauer, Schritte, Blutzucker, Stimmung, Energie und Anspannung. Je Tag gilt der verlässlichste Wert; bei Blutdruck, Blutzucker und Temperatur zählt jede Messung;
   - einen **CPAP-Nutzungsbericht** im üblichen Format: Nächte mit Nutzung, Nächte mit mindestens 4 Stunden und deren Anteil, mittlere Nutzungsdauer, mittlerer AHI, Median von Leckage und Druck (95. Perzentil);
   - **Fragebögen** mit den letzten Werten und Bereichen;
   - die **neuesten Laborwerte** (die letzten drei Befundtage).
   
   Gedruckt wird mit dem Druckdialog des Browsers; die Druckansicht blendet Kopfzeile und Bedienelemente aus. Eine neue Abhängigkeit für PDF braucht es nicht.
2. **Notfallpass** (Mappe, `/folder/emergency/`):
   - Felder: Blutgruppe, Allergien, Erkrankungen, Implantate und Geräte, Organspende, Weiteres (verschlüsselt);
   - die Medikamente kommen aus dem Medikationsplan;
   - bis zu fünf Kontakte aus dem Adressbuch;
   - gedruckt im Kartenformat (8,5 cm breit);
   - der Text sagt, dass der Pass den Notfalldatensatz der Gesundheitskarte und die Patientenverfügung nicht ersetzt.
3. **Export:** Beides steht im Datenexport.

## Alternativen

- **PDF-Erzeugung auf dem Server** (WeasyPrint, ReportLab): Das ist eine neue Abhängigkeit mit Systempaketen. Der Druckdialog kann ebenfalls „Als PDF sichern“.
- **QR-Code auf dem Notfallpass**, der zu einer Webseite führt: Dafür bräuchte es eine öffentlich erreichbare Seite mit Gesundheitsdaten. Das ist nicht gewollt.
- **Mitbringbogen direkt an die Fachperson senden:** Mit einer Freigabe sieht die Fachperson ohnehin mehr. Der Bogen ist für Termine ohne Freigabe gedacht.

## Konsequenzen

- Der Mitbringbogen zeigt nur eigene Daten. Fachleute sehen auf ihrer Seite die Freigabe (ADR-0051).
