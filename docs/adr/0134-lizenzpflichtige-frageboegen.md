# ADR-0134: ASRS, HIT-6 und MIDAS hinter einem Schalter

- Status: Angenommen
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Abschnitt 4.4; Ben am 2026-12-09: „Baue alle ein, ich will auch hier sehen was möglich ist“

## Kontext

Für ADHS (Z6) und Migräne (Z3) gibt es bekannte Fragebögen. Ihre Lizenz ist für kindly nicht geklärt, deshalb fehlten sie bisher (ADR-0128, ADR-0125). Ben möchte sie trotzdem sehen.

## Entscheidung

- **Drei Fragebögen**, alle hinter `KINDLY_LICENSED_QUESTIONNAIRES` (aus):
  - **ASRS-v1.1 Teil A** (6 Fragen, letzte 6 Monate).
    - Wortlaut aus der deutschen WHO-Übersetzung.
    - Wertung wie veröffentlicht: Fragen 1–3 zählen ab „Manchmal“, Fragen 4–6 ab „Oft“.
    - Ergebnis ist die Zahl der Antworten im markierten Bereich (0–6). Ab 4 heißt es „sprich es bei deiner Ärztin an“. Das ist eine Schwelle und keine Diagnose (ADR-0106).
  - **HIT-6** (6 Fragen):
    - 6, 8, 10, 11 oder 13 Punkte je Antwort, zusammen 36–78.
    - Bereiche „geringe oder keine“, „einige“, „erhebliche“, „schwere Auswirkungen“.
  - **MIDAS** (5 Fragen, Tage in 3 Monaten):
    - Tage je Frage von 0 bis 90, als Zahl eingegeben.
    - Ergebnis in Tagen, Grad I–IV.
    - Die Zusatzfragen A und B zählen nicht zur Wertung und fehlen.
- **Wo sie erscheinen:**
  - HIT-6 und MIDAS mit dem Baustein Kopfschmerz, ASRS mit dem Baustein „Alltag und Fokus“.
  - Bei eingeschaltetem Schalter gehört der Baustein Fragebögen zu den Paketen „Kopfschmerzen“ und „Alltag und Fokus“.
  - Im Bogen für die Neurologie stehen HIT-6 und MIDAS, im Bogen für die Psychiatrie ASRS, PHQ-9 und GAD-7.
- **Daten:**
  - Eigene Datentypen `q_headache` (Bereich Körper wie das Kopfschmerz-Tagebuch) und `q_focus` (Bereich Stimmung).
  - Die einzelnen Antworten liegen wie bisher in `q_items` und werden nie geteilt.
  - Frühere Ergebnisse bleiben lesbar, auch wenn der Schalter später aus ist (`INSTRUMENTS` kennt alle, `offered()` nur die freigegebenen).
- **Erweiterungen am Fragebogen-Modell:**
  - Fragen mit Tageszahl (`Item.days`).
  - Eine eigene Wertung (`scorer`) und Höchstwert (`top`).
  - Eine Einheit des Ergebnisses (`unit`).

## Lizenzstand (zu klären, bevor der Schalter in der Produktion an geht)

| Fragebogen | Rechteinhaber | Stand |
|---|---|---|
| ASRS-v1.1 | New York University und Ronald C. Kessler; WHO | Vervielfältigung, auch nichtkommerziell, nur mit Erlaubnis von NYU Technology Opportunities and Ventures (license.tov.med.nyu.edu) |
| HIT-6 | QualityMetric Inc. und GlaxoSmithKline | Lizenz von QualityMetric. Der deutsche Wortlaut stammt von Physiotutors und ist nicht die lizenzierte deutsche Fassung; er ist zu ersetzen. |
| MIDAS | Innovative Medical Research (Stewart, Lipton) | Erlaubnis anfragen. Deutscher Wortlaut: Formular der Medizinischen Universität Wien. |

## Alternativen

- **Ohne Schalter einbauen:** verworfen. Die Lizenzen sind ungeklärt.
- **Eigene, freie Fragen statt der Fragebögen:** verworfen. Sie wären nicht validiert, und Ben wollte genau diese Fragebögen sehen.

## Regulatorik

- **Zweckbestimmung:** passt.
  - Ein Fragebogen zeigt einen Wert und eine veröffentlichte Schwelle, wie PHQ-9 und MRS.
  - Die Seite sagt „kein Befund“.
- **Medizinprodukt:** gelb.
  - Ein Screening-Fragebogen für ADHS liegt nahe an der Diagnoseunterstützung.
  - Deshalb nennt das Ergebnis nur eine Schwelle und den Hinweis auf die Ärztin.
- **Neue Empfänger:** keine.
- **DSFA:** keine neue Datenart, nur neue Werte in bestehenden Bereichen.
