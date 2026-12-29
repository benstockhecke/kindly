# fddb (Ernährungstagebuch)

Stand der Recherche: 03.12.2026. Entscheidung: [ADR-0038](../adr/0038-fddb-modul.md).

## Wege an die Daten

- **Offizielle Programmschnittstelle:** keine (mehr). Eine API mit Tagebuch-Methoden gab es um 2011–2014; `fddb.info/api/` antwortet heute mit 403, robots.txt sperrt `/api/`.
- **CSV-Export:** nur auf der Website und nur von Hand. Er enthält nur die drei Makronährstoffe; das Format ist nicht dokumentiert. Hilfe-Artikel: https://help.fddb.info/hc/de/articles/360019848940
- **Synchronisation:** fddb schreibt nur nach Apple Health und Health Connect (Premium), dabei eine Summe pro Tag. Nach Garmin schreibt fddb nichts; Garmins eigenes Ernährungsprotokoll gibt Garmin über die Schnittstelle nicht heraus. Hilfe-Artikel: https://help.fddb.info/hc/de/articles/360020136319
- **Tagebuchseite mit Anmeldung lesen:** Diesen Weg nutzt kindly, optional und je Person einzuschalten.

## Seite und Anmeldung (Stand 12/2026)

- **Anmeldung:** `POST /db/i18n/account/?lang=en&action=login` mit `loginemailorusername` und `loginpassword`, Sitzungscookie `fddb`. Ob die Anmeldung geklappt hat, zeigt erst die nächste Seite: Nur angemeldet bietet sie „Logout“ an.
- **Tagebuch eines Tages:** `/db/i18n/myday20/?lang=en&p=<Start>&q=<Ende>`, beides Sekunden seit 1970. Ein Tag reicht von 02:00 deutscher Zeit bis eine Sekunde vor 02:00 des nächsten Tages; so stimmt die Grenze auch bei der Zeitumstellung.
- **Tabelle `myday-table-std`:**
  - Kopfzeile: Product | Calorific value | Fat | Carbohydrates | Protein.
  - Bei Gruppierung nach Mahlzeiten gibt es Gruppenzeilen (`myday-mealtotal`, „Lunch: 2 products“).
  - Je Eintrag eine Zeile: Uhrzeit versteckt in `span.mydayshowtime`, Menge und Name im ersten Feld.
  - Die letzte Zeile enthält die Tagessummen.
- **Leerer Tag:** Es gibt keine Tabelle `myday-table-std`, die Seite enthält aber weiterhin die Tabelle `md-chart` (geprüft). Fehlen beide, meldet kindly „Seite geändert“, damit eine veränderte Seite nicht als leerer Tag durchgeht.
- **Tabellen `fddb-myday-nutrients`:** weitere Tageswerte nach Beschriftung, zum Beispiel „Thereof sugar“, „Dietary fibre“, „Alcohol“, „Salt“.
- **Am 21. bis 23.10.2026** hat fddb die Seite umgebaut; Werkzeuge Dritter waren danach kaputt. kindly liest deshalb nach Spaltenüberschrift statt nach Position. Wenn die Summe der Einträge nicht zur Tagessumme passt, bricht kindly ab, statt falsche Zahlen zu speichern.

## Rechtliches

- **AGB, Ziffer 9** (Stand 02.12.2026, https://help.fddb.info/hc/de/articles/360019889019): Nutzung nur privat. Untersagt sind „über die … bereitgestellten Funktionalitäten und Schnittstellen hinausgehende Mechanismen, Software und/oder Skripte“.
- **AGB, Ziffer 10:** Sanktionen bis zur Sperrung des Kontos.
- **Vor einem kommerziellen Betrieb** ist eine schriftliche Zustimmung von fddb nötig.

## Vorlage

- Das Verhalten (Adressen, Zeitfenster, Seitenaufbau) ist aus dem MIT-lizenzierten Projekt ha-fddb (https://github.com/ak111pro/ha-fddb) erschlossen. Code ist nicht übernommen.
- Die Testseiten in `tests/test_fddb.py` sind selbst geschrieben und synthetisch.
