# ADR-0039: Energiebilanz, Verbrauch aus Tagebuch und Gewicht, eigene Messungen

- Status: Angenommen
- Datum: 2026-12-03
- Baut auf: [ADR-0007](0007-gemeinsames-datenmodell.md) (alles über Rohdaten), [ADR-0015](0015-gemeinsames-modell-umsetzung.md) (Tageswerte), [ADR-0017](0017-analyse-engine.md) (abgeleitete Werte), [ADR-0030](0030-quellenmodule-abschalten-reihenfolge.md) (Reihenfolge der Quellen), [ADR-0038](0038-fddb-modul.md) (Energieaufnahme)
- Geändert durch: [ADR-0040](0040-manuelle-eingaben-profil-offizieller-name.md)

## Kontext

Ben möchte:
- eine Energiebilanz (Aufnahme minus Verbrauch);
- aus der durchschnittlichen Bilanz und der Gewichtsentwicklung den eigenen Verbrauch schätzen;
- Körpermaße von einer Körperfettwaage, Maßband und Caliper eintragen;
- allgemein jeden abrufbaren Wert auch von Hand eintragen, wobei plausible eigene Werte Vorrang haben.

Beim Caliper trifft man allein selten dieselbe Stelle; die Werte schwanken deshalb stark.

Das ist etwas anderes als das zurückgenommene Tagebuch mit Fragen zum Befinden (ADR-0018): Hier geht es um Messwerte.

### Recherche (Stand 12/2026)

- **Intake-Balance-Methode:** Verbrauch ≈ durchschnittliche Aufnahme minus Änderung der Körperenergie.
  - Gegen doppelt markiertes Wasser geprüft: [Hall-Labor 2017](https://pubmed.ncbi.nlm.nih.gov/28651559/) und [Sanghvi et al. 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4515869) mit 140 Personen über 2 Jahre.
  - Über längere Zeiträume ist der Mittelwert genau, solange die Messungen keinen systematischen Fehler haben.
- **7.700 kcal pro kg:** eine Näherung. Bei längeren Veränderungen passt sich der Verbrauch an ([Hall et al. 2011, Lancet](https://pubmed.ncbi.nlm.nih.gov/21872751/); [Hall & Chow](https://pmc.ncbi.nlm.nih.gov/articles/PMC3880593)).
- **Kurzfristige Schwankungen:** Wasser und Glykogen bewegen das Gewicht von Tag zu Tag. Kurzfristige Gewichtsänderungen zeigen deshalb keine Energiebilanz ([Review](https://pmc.ncbi.nlm.nih.gov/articles/3302369)).
- **Selbst berichtete Aufnahme:** fast immer zu niedrig. Die Streuung des einzelnen Fehlers liegt nahe 20 %, einzelne Personen unterschätzen um bis zu 50 % ([1995](https://pubmed.ncbi.nlm.nih.gov/7869932/), [2001](https://pubmed.ncbi.nlm.nih.gov/11348556/), [McKenzie et al. 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC8106762)).
- **Nährwertangaben:**
  - EU-Leitlinie 2012: zwischen 10 und 40 g je 100 g ±20 %, darunter und darüber in festen Grammwerten.
  - USA (FDA): bis zu 20 % mehr Kalorien als angegeben.
  - Diese Werte stammen aus Wissen und sind nicht nachrecherchiert.
- **Verbrauch laut Uhr:** Der mittlere Fehler liegt bei allen Marken über 30 % ([JMIR 2022](https://pubmed.ncbi.nlm.nih.gov/35060915/), [BJSM 2020](https://bjsm.bmj.com/content/54/6/332.abstract)).
- **Taille zu Größe:** erkennt Herz-Kreislauf- und Stoffwechselrisiken besser als BMI und Taillenumfang allein; Richtwert 0,5 ([Ashwell et al. 2012](https://pubmed.ncbi.nlm.nih.gov/22106927/)).
- **Navy-Formel** ([Hodgdon & Beckett 1984](https://apps.dtic.mil/sti/pdfs/ADA143890.pdf)):
  - Standardfehler gegen Unterwasserwiegen etwa 2,7 bis 3,5 Prozentpunkte.
  - Gegen DXA in einer Armee-Stichprobe etwa 3,4 Prozentpunkte; sie unterschätzt eher ([2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10282178)).
- **Selbst gemessene Umfänge:** gut wiederholbar und nah an Fachpersonal. Übereinstimmung (ICC) Taille 0,97, Hüfte 0,96, Hals 0,84 ([Barrios et al. 2016](https://pmc.ncbi.nlm.nih.gov/articles/PMC4855335)).
- **Caliper:**
  - Körperfett nach Jackson-Pollock meist 3 bis 5 Prozentpunkte neben der Referenz; unterschätzt bei mehr Körperfett.
  - Stark abhängig von Messstelle, Gerät und messender Person ([Review](https://pmc.ncbi.nlm.nih.gov/articles/PMC5872598)).
- **Waagen mit Körperfettmessung (BIA):**
  - Nur als Trend unter gleichen Bedingungen brauchbar.
  - BF511 gegen DXA: im Mittel rund 3 Prozentpunkte zu niedrig, für den Einzelnen als „ungültig“ bewertet ([Studie](https://fac.ksu.edu.sa/sites/default/files/validity_of_a_commercial_bioelectrical_impedance_analysis_against_the_dxa_in_assessing_body_coposition_of_adult_males.pdf)).
  - Den „Grundumsatz“ der Waage berechnet sie aus einer Formel, sie misst ihn nicht.

## Entscheidung

1. **Energiebilanz** (Analyse, abgeleitete Werte):
   - „Energiebilanz“ je Tag = Energieaufnahme minus Energieverbrauch gesamt. Nur Tage mit beiden Werten zählen, ein fehlender Tag wird nie als 0 gewertet.
   - „Energiebilanz, Durchschnitt der letzten 7 Tage“: mindestens 5 von 7 Tagen.
   - Neuer Start-Tab „Energie und Gewicht“. Bestehende Nutzer legen ihn mit einem Knopf auf der Seite „Energie und Gewicht“ an.
2. **Verbrauch laut Tagebuch und Gewicht** (`analysis/energy.py`):
   - **Formel:** durchschnittliche Aufnahme minus Gewichtsänderung pro Tag mal 7.700 kcal, über 28 Tage.
   - **Gewichtsänderung:** Steigung nach Sen über alle Wiegungen des Fensters, mit Bereich und Korrektur für Autokorrelation (`methods.trend_test`). Nie erster gegen letzten Tag.
   - **Bedingungen:**
     - mindestens 80 % der Tage im Tagebuch;
     - mindestens 10 Wiegungen;
     - ein Tag unter der Hälfte der üblichen Aufnahme (Median des Fensters) gilt als unvollständig und fällt heraus.
   - **Ergebnis:** als Wert mit Bereich aus den Wiegungen. Benannt als Verbrauch, „der zu deinem Tagebuch passt“, kein Stoffwechselmaß. Die Seite erklärt die Fehlerquellen, ohne Ziele und ohne Wertung.
   - **Abgleich mit der Uhr:** zusätzlich „Verbrauch laut Uhr minus Schätzung“, als Wert und auf der Seite.
   - **Seite „Energie und Gewicht“** in der Analyse: aktuelles Ergebnis oder der letzte Zeitraum, der die Regeln erfüllt hat. Fehlt etwas, sagt die Seite, was.
3. **Eigene Messungen** (Seite „Meine Werte“ → „Eigene Messungen“):
   - **Körpermaße in einem Formular:**
     - Waage: Gewicht, Körperfett, Viszeralfett-Stufe, Skelettmuskelanteil; alles außer dem Gewicht als „Schätzung der Waage“ gekennzeichnet, ohne den Grundumsatz der Waage.
     - Maßband: Taille am Nabel, Hüfte, Hals, Größe.
     - Caliper: optional, 7 Hautfalten in mm, ohne Körperfett-Formel. Grund sind die schwankenden Messstellen, die die Forschung bestätigt.
   - **Berechnet:**
     - aus Taille und Größe das Taille-zu-Größe-Verhältnis;
     - auf Wunsch das Körperfett nach der Navy-Formel als Schätzung. Die Person wählt die Formel für Männer oder Frauen; kindly speichert kein Geschlecht.
     - Größe und Formelwahl werden beim nächsten Mal vorausgefüllt.
   - **Jeder andere Wert** aus dem Katalog lässt sich einzeln eintragen. Ausgenommen sind Laborwerte (eigene Seite) und berechnete Werte.
   - **Speicherung:** als Rohdatensatz der Quelle „kindly“, mit einer Datenart je Bereich (`entry_<bereich>`, Körper: `measurement`). Freigeben eines Bereichs gibt genau dessen eigene Eingaben frei.
   - **Plausibilität:** Werte außerhalb der Katalog-Grenzen werden abgelehnt. Weicht ein Wert mehr als 20 % vom Wert einer anderen Quelle am selben Tag ab, gibt es einen Hinweis; gespeichert wird trotzdem.
4. **Eigene Eingaben zuerst:**
   - An einem Tag mit eigener Eingabe zählt sie vor jeder Quelle, denn sie ist eine bewusste Messung oder Korrektur.
   - Die Reihenfolge der Quellen je Bereich kann das ändern.
   - Laborwerte sind ebenfalls eigene Eingaben und stehen ohnehin vorn.

## Begründung

- Die Intake-Balance-Methode ist die einzige geprüfte Methode, die mit Tagebuch und Waage auskommt. 28 Tage und die Steigung über alle Wiegungen dämpfen die Wasserschwankungen.
- Taille, Hals und Größe misst man allein zuverlässig. Damit liefern Maßband und Waage brauchbarere Verläufe als ein selbst geführter Caliper.

## Konsequenzen

- Bei wenigen, nicht zusammenhängenden Tagebuchtagen gibt es keine Schätzung. Die Seite sagt das.
- Episoden (Trainings, Schlafphasen) lassen sich weiter nicht von Hand anlegen. Tageswerte wie Schlafdauer oder Trainingsdauer schon.
- Eine eigene Eingabe ersetzt an ihrem Tag die Werte anderer Quellen für denselben Wert. Will man das nicht, löscht man sie oder ändert die Reihenfolge der Quellen.
