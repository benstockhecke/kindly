# ADR-0063: Nahrungsergänzung

- Status: Angenommen (Ben 2026-12-04: „neben Medikamenten will ich auch, dass Supplements getrackt werden können“)
- Datum: 2026-12-04

## Kontext

Viele Menschen nehmen Vitamine, Mineralstoffe, Omega-3 und anderes. Für sie und für Ärztinnen ist das wichtig zu wissen. Manche Mittel wirken mit Medikamenten zusammen, zum Beispiel Johanniskraut, Vitamin K oder Calcium. Außerdem lässt sich nur mit Startdatum vergleichen, was sich seitdem verändert hat.

## Entscheidung

1. **Art im bestehenden Modul „Medikamente“:** Das Feld `Medication.kind` unterscheidet „Medikament“ und „Nahrungsergänzung“. Plan, Einnahme, Abhaken, Unverträglichkeiten, Erinnerungen, Teilen (Bereich „Medikamente und Nahrungsergänzung“), Mitbringbogen, Notfallpass, Datenexport und der Vergleich „Seit …“ in den Wechseljahren funktionieren ohne eigenen Code.
2. **Einnahme ohne Erinnerung:** Das neue Feld `remind` legt fest, ob kindly erinnert.
   - Bei Medikamenten ist es vorausgewählt, bei Nahrungsergänzungen nicht.
   - Ohne Erinnerung steht die Einnahme trotzdem im Plan zum Abhaken.
3. **Darreichung „Pulver“** kommt dazu.
4. **Oberfläche:**
   - Die Seite heißt „Medikamente und Nahrungsergänzung“ und hat zwei Abschnitte.
   - Zwei Knöpfe „+ Medikament“ und „+ Nahrungsergänzung“ öffnen das Formular mit der passenden Art. Das Formular erscheint nur beim Hinzufügen oder Ändern.
   - Selten gebrauchte Felder (wofür, seit, bis, Notiz, E-Mail) stehen eingeklappt unter „Weitere Angaben“.
   - „Nebenwirkung notieren“ und „Nehme ich nicht mehr“ stehen auf der Karte unter „Mehr“.
   - Die Einnahmezeiten brechen auf dem Handy um, statt seitlich überzulaufen.
   - Im Mitbringbogen und auf der Fachseite stehen Nahrungsergänzungen unter einer eigenen Zwischenzeile in derselben Tabelle.
5. **Hinweis im Kopf der Seite:** Erzähl deiner Ärztin auch von Nahrungsergänzungen, manche wirken mit Medikamenten zusammen. Das ist allgemeine Information. kindly prüft keine Wechselwirkungen.

## Alternativen

- **Eigenes Modul „Nahrungsergänzung“:** Das hätte doppelten Code für Plan, Erinnerung und Teilen bedeutet. Außerdem sollen Fachleute Medikamente und Nahrungsergänzung zusammen sehen.
- **Wechselwirkungen prüfen:** Das wäre ein Medizinprodukt und bräuchte eine gepflegte Datenbank. Es gehört zum gesonderten Thema Medizinprodukt.
- **Nahrungsergänzung aus fddb übernehmen:** Ernährungstagebücher erfassen sie selten verlässlich. Das ist später möglich.

## Konsequenzen

- Bestehende Einträge bleiben Medikamente mit Erinnerung, ihr Verhalten ändert sich nicht.
- Eine Freigabe des Bereichs „Medikamente“ umfasst jetzt auch Nahrungsergänzungen. Der Name des Bereichs sagt das.
