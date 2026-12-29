# ADR-0053: Frauengesundheit

- Status: Angenommen (Ben 2026-12-04: „Frauengesundheit … da gehört auch Schwangerschaft und Wechseljahre dazu“)
- Datum: 2026-12-04

## Kontext

Zyklus, Kinderwunsch, Schwangerschaft, die Zeit nach der Geburt und die Wechseljahre prägen Gesundheit und Befinden über Jahrzehnte. Diese Daten gehören zu den sensibelsten überhaupt; in manchen Ländern wurden Zyklus-Apps zur Beweisquelle. kindly soll dabei nicht bevormunden und nichts aus einem Namen schließen.

## Entscheidung

1. **Nur auf Wunsch:** Der Bereich erscheint erst, wenn die Person im Profil „Frauengesundheit zeigen“ einschaltet. Dann gibt es einen eigenen Menüpunkt.
2. **Eine Seite, Inhalt nach Lebensphase:**
   - Die Phasen sind Zyklus, Kinderwunsch, Schwangerschaft, nach der Geburt und Wechseljahre.
   - Phase und Daten (Geburtstermin, Geburt) sind **verschlüsselt** (`WomenSettings`).
3. **Tageseintrag** (Datensatz `women_day`, einer je Tag):
   - Blutung 0–4, Unterleibsschmerzen 0–3, weitere Beschwerden (Kopf, Brust, Blähbauch, Haut, Stimmung, Müdigkeit, Heißhunger, Rücken);
   - Basaltemperatur und Ovulationstest: bei Kinderwunsch sichtbar, sonst nur in der ausführlichen Ansicht;
   - in den Wechseljahren Hitzewallungen (Anzahl) und Nachtschweiß (0–3).
   - Die Zahlen werden Werte im Bereich „Frauengesundheit“ und stehen damit auch in Analysen, etwa Hitzewallungen gegen Schlaf.
4. **Zyklus:**
   - Eine Periode beginnt mit mindestens leichter Blutung nach mindestens zwei blutungsfreien Tagen; eine Schmierblutung vorher verschiebt den Beginn nicht.
   - Die nächste Periode wird aus dem Median der letzten sechs Zyklen geschätzt, mit kürzestem und längstem Zyklus als Spanne.
   - **Ausdrücklich keine fruchtbaren Tage und keine Verhütung.** Das wäre ein Medizinprodukt, und Kalendermethoden sind unzuverlässig.
   - Ein Monatskalender zeigt Periode, Schmierblutung und erwartete Tage.
5. **Schwangerschaft:**
   - SSW x+y und Trimester ab Geburtstermin oder letzter Periode (+280 Tage);
   - die üblichen Termine nach den Mutterschafts-Richtlinien (drei Ultraschall-Screenings, Zuckertest, Klinik), je mit „in den Kalender“;
   - der Rhythmus der Vorsorge;
   - Links zu Gewicht, Blutdruck und Medikamenten.
6. **Nach der Geburt:** Wochen seit der Geburt, Hinweis auf Wochenbett und Nachuntersuchung, EPDS.
7. **Wechseljahre:** Blutungen weiter erfassbar, Hitzewallungen und Nachtschweiß, monatlich die MRS.
8. **Teilen:** eigener Bereich „Frauengesundheit“, in keiner Rollen-Vorlage vorausgewählt.

## Alternativen

- **Fruchtbarkeitsfenster und Eisprung-Vorhersage:** Medizinprodukt (MDR), Haftung, falsche Sicherheit. Nicht vorgesehen.
- **Eigene Zyklus-App einbinden** (z. B. Import aus Apple Health oder Clue): Das ist möglich, sobald eine solche Quelle angebunden wird; das Modell (Blutung 0–4) passt.
- **Schwangerschaftswochen-Inhalte** („Ihr Baby ist so groß wie …“): Diese Inhalte müssten gepflegt werden und haben wenig Nutzen für die Gesundheitsdaten. Nicht vorgesehen.

## Konsequenzen

- Die Tageswerte selbst liegen wie alle Werte unverschlüsselt unter RLS. Verschlüsselt sind die Lebensphase und die Daten der Schwangerschaft. Ob jemand schwanger ist, lässt sich so nicht aus einer Tabelle lesen. Gewicht und Blutdruck verraten es nicht allein.
