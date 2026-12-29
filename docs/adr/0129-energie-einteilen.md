# ADR-0129: Energie einteilen (Zielgruppe Z7, Long COVID und ME/CFS)

- Status: Angenommen
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Z7

## Kontext

Menschen mit Long COVID oder ME/CFS teilen ihre Energie ein (Pacing). Sie wollen sehen, wie Belastung und Befinden zusammenhängen. Viele von ihnen haben sehr wenig Energie für Eingaben.

## Entscheidung

- **Thema `energy`** („Energie einteilen“) mit dem Baustein „Energie im Blick“ (App `energy`).
- **Ein Tippen am Tag:**
  - Fünf große Knöpfe („sehr wenig“ bis „viel“) schreiben die Energie ins vorhandene Tagebuch (`general.energy`, 0–100).
  - Es gibt keine Pflichtfelder, und alles Weitere ist freiwillig.
  - „Energie jetzt“ steht als Tageseintrag in „Heute“.
- **Tägliche Belastung:** Schritte und, mit eigener Pulsgrenze, die Minuten darüber. Sie stehen 14 Tage lang neben Energie und Stimmung.
- **Eigene Pulsgrenze:**
  - Die Person trägt sie ein, selbst oder ärztlich festgelegt (`kindly:energy.hr_limit`, ein eigener Eintrag, damit Änderungen sichtbar bleiben). kindly schlägt keine Grenze vor.
  - Die Minuten darüber rechnet kindly aus dem Puls über den Tag der Uhr. Diesen Garmin-Datentyp `heart_rate` gibt es schon. Lücken über 5 Minuten zählen nicht mit (Uhr abgelegt).
- **Tage nach großer Belastung:**
  - Ein Tag gilt als groß, wenn seine Schritte im oberen Viertel der letzten 60 Tage und über dem Median liegen.
  - Gezeigt wird die Energie am Tag danach und zwei Tage danach, neben dem sonstigen Mittel. Das ist beschreibend, keine Vorhersage.
- **`KINDLY_PACING_HINTS`** (aus) schaltet den Satz „Vielleicht tut dir heute weniger gut“ frei. Er erscheint nur, wenn gestern ein großer Tag war und die Energie nach mindestens zwei früheren großen Tagen niedriger war als sonst.
- **Bogen „Hausarztpraxis: Belastungswoche“** (14 Tage): Schritte, Minuten über der Grenze, Energie und Stimmung je Tag, dazu Schlaf, Ruhepuls und Medikamente.

## Alternativen

- **Eine eigene Erschöpfungs-Skala:** zurückgestellt. Die Energie des Tagebuchs misst dasselbe Erleben und ist schon in allen Analysen.
- **Eine „Energiekonto“-Anzeige (wie viel heute noch geht):** verworfen. Das wäre eine Vorhersage und Therapiesteuerung.

## Konsequenzen

- Ohne Pulsgrenze bleibt die Spalte weg. Ohne Garmin-Puls über den Tag bleibt sie leer.
- Der neue Schalter steht in `docs/zweckbestimmung.md` und in `compose.release.yaml` (Voreinstellung aus).

## Regulatorik

- **Zweckbestimmung:** passt: sammeln, nebeneinander anzeigen, mit dem eigenen Verlauf vergleichen, teilen.
- **Medizinprodukt:**
  - Ohne Schalter: grün.
  - Mit Schalter: gelb. „Heute lieber weniger“ ist nahe an einer Empfehlung zur Belastung; der Schalter bleibt aus bis zur anwaltlichen Prüfung (Abschnitt 4.2).
- **Neue Empfänger:** keine.
- **DSFA:** keine Änderung.
