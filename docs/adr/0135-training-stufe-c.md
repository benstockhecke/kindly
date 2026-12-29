# ADR-0135: Stufe C: kindly passt die Menge eines Trainingsplans an

- Status: Angenommen, nur hinter Schalter (aus); in der Produktion nur mit CE-Kennzeichnung
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Abschnitt 4.1; Ben am 2026-12-09: „C umsetzen“

## Kontext

- **Stufe A (ADR-0126)** zeigt Möglichkeiten für den Tag.
- **Stufe B (ADR-0127)** gibt der Fachperson Rückmeldungen zu ihrem Plan, und die Fachperson ändert den Plan selbst.
- **Stufe C** lässt die Software die Menge des Trainings anpassen. Gemeint sind auch Menschen mit Depression, für die Bewegung Teil der Behandlung ist.

Das ist Software, die eine Therapie steuert, und damit ein Medizinprodukt (MDR, Regel 11, voraussichtlich Klasse IIa). Ben will trotzdem sehen, wie es aussähe.

## Entscheidung

- **Schalter `KINDLY_TRAINING_ADAPT`** (aus):
  - Auf kindly-dev und Staging an, in der Produktion aus.
  - `docs/zweckbestimmung.md` nennt ihn ausdrücklich als Medizinprodukt-Funktion.
- **Nur mit Rahmen der Fachperson:**
  - Beim Vorschlag eines Trainingsplans kreuzt die Fachperson „kindly darf die Menge anpassen“ an.
  - Sie setzt die niedrigste und höchste Menge in Prozent des geschriebenen Plans: Voreinstellung 80–120 %, möglich 50–150 %.
  - Die Person sieht das vor dem Annehmen in klaren Worten. Das Annehmen ist ihre Zustimmung.
  - Eigene Pläne der Person: seit ADR-0136 auch auf ihre eigene Entscheidung.
- **Regel, höchstens ein Schritt pro Woche**, aus der Vorwoche: erledigte gegen geplante Einheiten, Anstrengung und Stimmung danach (Z5), „Wie fühlst du dich heute?“ (Z4).
  - **10 % weniger**, wenn eine dieser Bedingungen gilt:
    - weniger als die Hälfte der Einheiten erledigt;
    - Anstrengung im Mittel 8 oder mehr;
    - Stimmung danach meist schlechter;
    - meist müde oder erschöpft.
  - **5 % mehr**, wenn alle diese Bedingungen gelten:
    - mindestens 80 % der Einheiten erledigt;
    - mindestens zwei Rückmeldungen;
    - Anstrengung höchstens 6;
    - Stimmung gleich oder besser;
    - kein müdes Befinden.
  - Sonst bleibt die Menge gleich.
  - Die Menge bleibt immer im Rahmen der Fachperson.
  - Angepasst werden nur Wiederholungen und Gewicht. Gewichte werden auf 0,5 kg gerundet. Übungen, Sätze und Tage bleiben.
- **Die eigene Entscheidung hat Vorrang:**
  - Mit „Menge der letzten Woche behalten“ nimmt die Person den Schritt der Woche zurück.
  - Das wird mit Grund gespeichert, damit die Fachperson es sieht.
- **Sicherheit:**
  - Hat ein Fragebogen in den letzten 14 Tagen Gedanken an Selbstverletzung erfasst (PHQ-9 Frage 9, EPDS Frage 10), hält die Anpassung an. Der Plan bleibt dann, wie er war.
  - Statt eines Trainingsschritts erscheint die Krisenhilfe.
- **Nachvollziehbar:**
  - Jede Woche wird mit Menge und Gründen am Plan gespeichert (`spec.adapt.weeks`).
  - Person und Fachperson sehen dieselbe Tabelle „Menge je Woche“.
  - Gerechnet wird nur auf der Seite der Person. Die Fachseite zeigt nur Gespeichertes.
- **Hevy** bekommt die Übungen in der Menge der aktuellen Woche.

## Alternativen

- **Ganz weglassen** (Empfehlung aus dem Auftrag): Ben hat anders entschieden. Der Schalter hält es aus der Produktion heraus.
- **Freie Anpassung ohne Rahmen der Fachperson:** verworfen. Ohne fachliche Grenze wäre es noch riskanter, und die Fachperson verlöre die Verantwortung für ihren Plan.
- **Lernendes Modell statt fester Regel:** verworfen. Eine feste, lesbare Regel lässt sich prüfen, erklären und später klinisch bewerten.

## Konsequenzen

- Keine Migration: Der Rahmen und die Wochen liegen im bestehenden JSON-Feld `spec`.
- Für eine echte Nutzung fehlen:
  - die Konformitätsbewertung nach MDR mit Benannter Stelle;
  - ein Qualitätsmanagement (ISO 13485);
  - ein Risikomanagement (ISO 14971);
  - eine klinische Bewertung der Regel.
  - Möglich wäre auch ein eigener DiGA-Weg.

## Regulatorik

- **Zweckbestimmung:** passt **nicht**. „Therapien steuern“ ist ausdrücklich nicht der Zweck von kindly. Deshalb bleibt der Schalter in der Produktion aus.
- **Medizinprodukt:** rot (Regel 11, voraussichtlich IIa).
- **Neue Empfänger:** keine.
- **DSFA:** vor jeder echten Nutzung ergänzen (automatisierte Entscheidung über Gesundheitsdaten, Art. 22 DSGVO prüfen).
