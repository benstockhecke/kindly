# ADR-0050: Fragebögen

- Status: Angenommen (Ben 2026-12-04)
- Datum: 2026-12-04

## Kontext

Therapeut/innen und Ärzt/innen arbeiten mit validierten Fragebögen. Im Verlauf ausgefüllt, zeigen sie Veränderungen besser als Einzelwerte. Gültig sind sie nur im veröffentlichten Wortlaut, und ihre Lizenzen unterscheiden sich.

## Entscheidung

1. **Instrumente** (`questionnaires/instruments.py`), mit Quelle und Lizenzangabe:

   | Fragebogen | Wofür | Wo sichtbar |
   |---|---|---|
   | PHQ-9 | Depressivität | Psyche |
   | GAD-7 | Ängstlichkeit | Psyche |
   | EPDS | nach der Geburt | Frauengesundheit |
   | MRS | Wechseljahre, mit Unterskalen | Frauengesundheit |

   - Fragebögen der Frauengesundheit erscheinen nur, wenn der Bereich eingeschaltet ist.
   - Der Wortlaut bleibt der veröffentlichte, mit „Sie“. Er wird nicht über das i18n-System übersetzt, sondern liegt je Sprache vor.
2. **Nicht aufgenommen** wegen der Lizenz: WHO-5 (nur nicht kommerziell), ISI und Epworth (Lizenz über Mapi).
3. **Speicherung als drei Rohdatensätze**, damit niemand die Antwort zur Selbstverletzung herausrechnen kann:
   - im Bereich (Befinden oder Frauengesundheit) nur der Summenwert und die Unterskalen;
   - die Einzelantworten in einem Datensatz ohne Bereich, also nie geteilt;
   - die Antwort auf die Frage zur Selbstverletzung (PHQ-9 Frage 9, EPDS Frage 10) im Bereich „Drang und Selbstverletzung“, also nur mit dessen ausdrücklicher Freigabe.
4. **Werte im Katalog:** Summen und MRS-Unterskalen als `kindly:q.*`. Damit erscheinen sie in „Meine Werte“, in Analysen und, je nach Freigabe, bei Fachleuten.
5. **Auswertung:**
   - der Bereich nach den veröffentlichten Schwellen;
   - die Veränderung zum letzten Mal, „deutlich“ ab der zuverlässigen Veränderung (PHQ-9 5 Punkte, GAD-7 4, EPDS 4, MRS 5);
   - keine Diagnose, das sagt der Text ausdrücklich;
   - ist die Antwort zur Selbstverletzung größer als 0, zeigt die Ergebnisseite den Hilfe-Hinweis (Telefonseelsorge, 112, Krisenplan). Niemand wird automatisch alarmiert.
6. **Erinnerungen:** wählbar alle 7, 14 oder 30 Tage (Art „questionnaire“). Sie sind fällig, wenn das letzte Ausfüllen länger her ist.

## Offen

- Den Wortlaut vor dem echten Einsatz Wort für Wort gegen die offiziellen Vorlagen prüfen (PHQ-D, GAD-7 deutsch, EPDS nach Bergant, MRS der ZEG). kindly hat ihn nach bestem Wissen übernommen.
- Lizenzen vor kommerziellem Einsatz noch einmal bestätigen.
- Fachleute können Fragebögen zuweisen; das kommt mit dem Behandlungsplan (ADR-0051).
