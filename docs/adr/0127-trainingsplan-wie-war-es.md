# ADR-0127: Trainingsplan von Fachleuten mit „Wie war es?“ (Zielgruppe Z5, Stufe B)

- Status: Angenommen
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Z5

## Kontext

Trainerinnen, Physio- und Sporttherapeuten können der Person schon einen Trainingsplan vorschlagen (ADR-0051, ADR-0056). Für Stufe B fehlten zwei Dinge:
- die Rückmeldung nach jeder Einheit;
- ein Weg, den Plan zu ändern.

kindly selbst schlägt keine Änderung vor; das wäre Stufe C (Abschnitt 4.1).

## Entscheidung

- **„Wie war es?“:**
  - Hakt die Person eine Einheit ihres Trainingsplans ab, fragt der Plan nach der Anstrengung (0 sehr leicht bis 10 so hart wie möglich) und der Stimmung danach (viel schlechter bis viel besser).
  - Die Frage bleibt eine Woche lang für die jeweils letzte Einheit ohne Antwort stehen. Beides ist freiwillig.
  - Gespeichert werden nur Zahlen am Plan-Eintrag (`careplan_task.feedback`), unter derselben Zeilensicherheit. Sie werden gesperrt geschrieben wie die Haken (DA-22).
- **Die Fachperson sieht** bei den eigenen Vorschlägen auf der Fachseite (Reiter „Plan und Vorschläge“) die erledigten Tage und je Einheit Anstrengung und Stimmung. Die Datenbankregeln dafür gelten bereits (`suggest_read`).
- **Die Fachperson ändert den Plan:**
  - Ein neuer Trainingsplan-Vorschlag kann „ersetzen“, was dieselbe Fachperson vorher vorgeschlagen hat und was aktiv ist.
  - Bis die Person annimmt, ändert sich nichts. Mit dem Annehmen endet der alte Plan.
- **kindly schlägt keine Änderung vor.** Es gibt keine automatische Anpassung von Umfang, Gewicht oder Häufigkeit.

## Alternativen

- **Die Fachperson ändert den aktiven Plan direkt:** verworfen. Das wäre eine Änderung ohne Einwilligung der Person; die Datenbankregeln erlauben Fachleuten bewusst nur Vorschläge.
- **„Wie war es?“ als eigener Tagebuchwert:** zurückgestellt. Am Plan-Eintrag sieht die Fachperson genau die Antworten zu ihrem Plan und keine anderen Tagebuchdaten.

## Konsequenzen

- Migration `careplan 0008_feedback`, ein neues JSON-Feld.
- Das Feld gehört zum Plan-Eintrag und ist im Export enthalten wie die Haken.

## Regulatorik

- **Zweckbestimmung:** passt: Die Person sammelt und teilt, die Fachperson entscheidet.
- **Medizinprodukt:** grün. Die Software steuert nichts; Stufe C bleibt ausgeschlossen.
- **Neue Empfänger:** keine. Es geht nur an die Fachperson, der die Person die Vorschläge erlaubt hat.
- **DSFA:** keine Änderung.
