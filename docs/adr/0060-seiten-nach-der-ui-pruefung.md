# ADR-0060: Seiten nach der UI-Prüfung

- Status: Angenommen (Ben 2026-12-04)
- Datum: 2026-12-04

## Kontext

Die UI-Prüfung vom 2026-12-04 hat mehrere Probleme einzelner Seiten gefunden:
- doppelte Kacheln und lange Filter in „Meine Werte“;
- Linien für Werte mit wenigen Stufen;
- wertend wirkende Zahlen bei Stimmungswerten;
- eine schmale Freigabe-Karte;
- „Entfernen“ unter jedem Skill;
- eine 4.100 px lange Fachseite.

## Entscheidung

1. **„Meine Werte“:**
   - Die Werte „auf einen Blick“ erscheinen nicht noch einmal darunter.
   - Filter und Überschriften tragen **kurze Bereichsnamen** (`sharing.domains.SHORT`); die lange Beschreibung steht im Tooltip.
   - Die Linkzeile wich zwei Knöpfen (Monatskalender, Wert eintragen); die Unterseiten sind jetzt Reiter von „Verlauf“.
2. **Werte mit wenigen Stufen** (Blutung, Unterleibsschmerz, Ovulationstest, Kopfschmerz, Selbstverletzung) zeigen **Punkte an den Tagen, an denen es vorkam**, und „an n/m der Tage“ statt einer Linie.
3. **Eigene Einschätzungen der Psyche** zeigen statt „▲ +11 ggü. Median“ die Worte **„höher als sonst“, „etwa wie sonst“, „niedriger als sonst“**. Als „wie sonst“ gilt eine Abweichung von weniger als einer halben Streuung.
4. **„1 Tage“** heißt jetzt „ein Tag mit Wert“.
5. **Freigabe-Karte:**
   - breiter;
   - Angaben untereinander statt in zwei Spalten;
   - Bereiche als Chips, ruhende Bereiche mit ⏸;
   - „Freigabe beenden“ fragt nach.
6. **Skills:** „Entfernen“ gibt es nur im Modus „Liste bearbeiten“.
7. **Fachseite mit Reitern:**
   - Überblick (seit dem letzten Blick, Schwerpunkt, Normalbereiche, Wochenkarte);
   - Werte (Werte, Verläufe, Tagestabelle, Labor, Mahlzeiten);
   - Medikamente und Dokumente;
   - Plan und Vorschläge (Kalender, Aufgaben, Paket empfehlen).
   
   Gast-Links zeigen weiter alles auf einer Seite.
8. **Kleinigkeiten:** Beim Check-in stehen „Speichern“ und der Link auf einer Linie. Die Schnelleingabe auf der einfachen Startseite ist niedriger.

## Konsequenzen

- Der Dateiknopf beim Hochladen zeigt die Sprache des Browsers. Bei deutschsprachigen Browsern ist das richtig; eine eigene Gestaltung lohnt den Aufwand nicht.
