# ADR-0080: Import aus YAZIO

- Status: Angenommen
- Datum: 2026-12-06

## Kontext

Ben: „Anschließend baue ein Modul für einen Import aus yazio.“ Danach: „Weg A.“

YAZIO hat keine öffentliche Schnittstelle. Die App spricht mit einer undokumentierten unter `https://yzapi.yazio.com`. Community-Projekte haben sie nachgebaut, widersprechen sich aber in Version, Kodierung der Anmeldung und Einheit der Nährwerte (`docs/quellen/yazio.md`).

Zur Wahl standen:
- **Weg A:** die Schnittstelle der App, wie bei fddb auf eigenes Risiko;
- **Weg B:** ein Export aus der App zum Hochladen. Ob es den noch gibt und in welchem Format, ist unklar.

## Entscheidung

### Erst prüfen, dann bauen

- **Strukturtest:** `probe_yazio` (`sources/yazio/probe.py`) prüft den Aufbau der Antworten. Ausgegeben werden nur Statuscodes, Feldnamen und Arten der Werte, nie Daten. Ein Test stellt das sicher.
- **Ergebnis vom 2026-12-06:**
  - Die Anmeldung funktioniert als Formular über v15.
  - Alle Endpunkte antworten unter v15, v16 und v20 gleich.
  - Mengen kommen in der Grundeinheit des Produkts (g oder ml).
  - Nährwerte gelten **pro Gramm**.
  - Schnelleinträge bringen ihre Nährwerte selbst mit.

### So wird ein Tag gelesen

1. **Tagebuch:** `GET /v15/user/consumed-items?date=` liefert Produkte, Schnelleinträge und Rezeptportionen.
2. **Produkte:** `GET /v15/products/<id>` liefert die Nährwerte je Gramm, die mit der Menge malgenommen werden. Ein Produkt wird pro Lauf nur einmal geladen, denn Produkte sind für alle gleich.
3. **Gegenprobe:** `GET /v15/user/widgets/daily-summary?date=` liefert YAZIOs eigene Energie je Mahlzeit.
   - Liegt unsere Summe darüber, oder darunter ohne Rezept, gilt der Tag als „Schnittstelle geändert“. Es wird nichts gespeichert.
   - Grund: Ein falscher Faktor bei den Nährwerten wäre sofort hundertfach falsch. Lieber gar keine Zahlen als falsche.
4. **Rezepte:** Ihr Aufbau ist noch unbekannt, im Testkonto gab es keine. Was YAZIO je Mahlzeit über unsere Einträge hinaus zählt, wird als ein Eintrag „Rezepte“ mit Energie und Makronährstoffen übernommen, ohne Einzelheiten.

### Gespeichert wie bei fddb

- **Gleiches Format:** `{"entries": [...], "totals": {...}}` mit Name, Menge, Uhrzeit, Mahlzeit, Energie, Fett, Kohlenhydraten, Eiweiß, Zucker und Ballaststoffen.
- **Mahlzeitenseite:** Sie (`health/meals.py`) zeigt fddb und YAZIO. Sind beide verbunden, gilt das zuletzt gelesene Tagebuch. Beide zusammen würden alles doppelt zählen.
- **Gemeinsames Modell:** Die Tagessummen landen dort als Werte des Bereichs Ernährung. Wie bei fddb zählt der laufende Tag erst, wenn er vorbei ist.
- **Kein Salz:** Natrium wird nicht übernommen, weil die Einheit (g oder mg je Gramm) nicht geprüft ist.

### Risiko und Schutz der Anmeldung

- **Einwilligung:** wie fddb (ADR-0038) auf eigenes Risiko, mit Hinweisen und Häkchen vor dem Verbinden. Der Erklärungssatz ist für YAZIO angepasst („wie die YAZIO-App“). In den Hinweisen steht jetzt der kurze Name („YAZIO“, „fddb“) statt der langen Bezeichnung.
- **Zugangsdaten:** E-Mail-Adresse und Passwort liegen nur verschlüsselt für den Worker. Sie gehen nur per HTTPS an `yzapi.yazio.com`, ohne Weiterleitungen zu folgen.
- **Token:** Das Zugangstoken liegt nur im Speicher des Workers. Läuft es ab, meldet sich der Worker einmal neu an.
- **Protokoll:** Nichts aus Anfragen oder Antworten wird protokolliert.
- **Konto:** Es wird über einen Hash der Adresse erkannt.

### Die Kennungen der App

- **Was sie sind:** Die Anmeldung braucht `client_id` und `client_secret` der YAZIO-App. Sie sind in jeder App gleich und von Community-Projekten veröffentlicht.
- **Woher sie kommen:** Sie stehen nicht im Repository, weil sie YAZIO gehören und nicht uns. Der Betrieb setzt sie als `KINDLY_YAZIO_CLIENT_ID` und `KINDLY_YAZIO_CLIENT_SECRET`, auf kindly-dev über die nicht eingecheckte `.env`.
- **Ohne die Kennungen:** Das Modul ist aus und erscheint nirgends.

## Alternativen

- **Weg B, Export hochladen:** Ob und in welchem Format es ihn gibt, ist ungewiss. Er müsste außerdem von Hand wiederholt werden. Verworfen für jetzt, aber als Ergänzung später möglich.
- **v16 oder v20:** Die Antworten sind gleich. v15 ist am besten beschrieben, und ab v20 verlangt YAZIO laut einem Community-Projekt einen passenden User-Agent der App.
- **Summen nur aus der Tageszusammenfassung:** Damit gäbe es keine Einzeleinträge, keinen Zucker und keine Ballaststoffe. Deshalb dient sie nur als Gegenprobe und für Rezepte.

## Konsequenzen

- **Ändert YAZIO seine Schnittstelle,** stoppt der Abruf mit „kindly muss angepasst werden“. `probe_yazio` hilft beim Nachsehen.
- **Rezepte** erscheinen nur als Summe je Mahlzeit. Mit einem echten Rezept im Konto lässt sich der Aufbau prüfen und nachrüsten.
- **Vor der Vermarktung** müssen wie bei fddb die Nutzungsbedingungen geklärt und am besten YAZIOs Zustimmung eingeholt werden.
- **Für die Produktion** muss Ben die beiden Kennungen in `/opt/kindly/.env` eintragen. Ohne sie bleibt das Modul dort aus.
