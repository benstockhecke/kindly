# ADR-0130: Rauchstopp (Zielgruppe Z8)

- Status: Angenommen
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Z8

## Kontext

Wer mit dem Rauchen aufhört, möchte sehen, wie sich der Körper verändert, und das Verlangen festhalten. Ersparnis-Zähler und Serien („23 Tage rauchfrei“) erzeugen Druck und machen einen Rückfall zum Versagen (konzept/selbstfuersorge.md).

## Entscheidung

- **Thema `smokefree`** („Rauchstopp“) mit dem Baustein „Rauchfrei“, in der App `consumption` und im Bereich „Genussmittel“ (ADR-0124).
- **Stopp-Datum:**
  - Ein Eintrag am Tag des Stopps, auch rückwirkend (`kindly:smoking.stop`, Markierung). Es gilt der jüngste.
  - Ein neuer Stopp nach einem Rückfall ist einfach ein neues Datum, ohne Kommentar.
- **Verlangen** von 0 bis 10 mit einem Tippen (`kindly:smoking.craving`), dazu optional die Zahl der Zigaretten am Tag. Es gibt keine Pflichtfelder.
- **Verlauf:**
  - Ruhepuls, HRV und Schlaf: Mittel seit dem Stopp neben dem Mittel der vier Wochen davor.
  - Dazu ein ruhiger Satz: „Dein Stopp: … So haben sich deine Werte seitdem entwickelt.“
  - Bewusst ohne Zahl der Tage seit dem Stopp, ohne Ersparnis und ohne Serie.
- **Selbstversuch „Vier Wochen rauchfrei“** (28 Tage): Ruhepuls, HRV, Schlaf und Verlangen.
- „Verlangen heute“ steht als Tageseintrag in „Heute“.

## Alternativen

- **Ein Zähler „Tage rauchfrei“ und gespartes Geld:** verworfen, siehe Kontext. Der Auftrag schließt Zähler mit Druck aus.
- **Das Verlangen als Frage im Tagebuch:** zurückgestellt. Der eigene Eintrag liegt im Bereich „Genussmittel“ und lässt sich getrennt von der Stimmung freigeben.

## Konsequenzen

- Der Bereich „Genussmittel“ enthält jetzt Alkohol und Rauchen. Eine Freigabe dieses Bereichs zeigt beides.

## Regulatorik

- **Zweckbestimmung:** passt: sammeln, mit dem eigenen Verlauf vergleichen.
- **Medizinprodukt:** grün. Es gibt keine Entwöhnungstherapie, keine Nikotinersatz-Empfehlung und keine Vorhersage.
- **Neue Empfänger:** keine.
- **DSFA:** keine Änderung.
