# ADR-0194: Entwickelt wird auf GitHub

- Status: Angenommen
- Datum: 2026-12-29
- Ändert: ADR-0193

## Kontext

Bis Version 1.0.0 lag die Entwicklung in einem internen Repository. Ein Skript erzeugte daraus je Version den
öffentlichen Stand (ADR-0193, Abschnitte 2 und 3). Beiträge anderer ließen sich so nicht direkt übernehmen, und
niemand sah, woran gearbeitet wird. Ben: „damit andere von Weiterentwicklungen ebenfalls profitieren“.

## Entscheidung

- **Das öffentliche Repository ist das Hauptrepository.** Code, Tests, Anleitungen und Entscheidungen entstehen dort.
- **Nach `main` kommt nur, was alle Prüfungen besteht**, über einen Pull Request.
- **Was nur eine einzelne Installation betrifft, bleibt privat:** Zugänge, Rechnernamen, Betriebsskripte, Unterlagen.
  Eine Installation, die eigene Voreinstellungen oder Dateien braucht (Fragebögen unter Lizenz, fremde Logos), legt
  sie beim Bauen ihrer Images dazu.
- **Geprüft wird vor dem Hochladen**, nicht danach: Muster für Geheimnisse und Persönliches in Inhalt,
  Commit-Nachricht und Absender.
- **Sicherheitslücken** werden verdeckt behoben und mit der Version veröffentlicht.

## Alternativen

- **Weiter exportieren, nur öfter:** wenig Umbau und ein Puffer vor der Öffentlichkeit, aber Beiträge blieben Handarbeit.
- **Alles in ein öffentliches Repository:** ein einziger Ort, aber Betriebsdetails und interne Unterlagen gehören nicht
  hinein.

## Konsequenzen

- Es gibt keinen Puffer mehr: Was hochgeladen ist, ist öffentlich.
- Fehlerberichte und Beiträge brauchen Zeit für Antworten.
- Wer beiträgt, stellt seinen Teil unter die AGPL. Eine spätere Änderung der Lizenz bräuchte dafür die Zustimmung aller
  Beteiligten.
