# ADR-0077: Claude rollt auf Anweisung aus, ohne Zugang zur Produktion

- Status: Angenommen
- Datum: 2026-12-06

> **Fassung für die Veröffentlichung.** Das Original beschreibt den Aufbau einer einzelnen Installation (Rechner, Netz, Anbieter). Hier steht, was davon für das Projekt gilt.

## Kontext

Der KI-Assistent soll Versionen ausrollen, aber nie echte Gesundheitsdaten sehen können. Ein Zugang zur Produktion (SSH, Docker) hieße Zugriff auf die Datenbank.

## Entscheidung

**Pull statt Push:** Die Produktion holt sich ein freigegebenes Release selbst. Der Assistent gibt nur frei, und nur auf ausdrückliche Anweisung.

- **Freigabe:** eine Markierung in der Registry auf genau dem geprüften Image.
- **Übernahme:** Die Produktion prüft regelmäßig, ob es eine neue Markierung gibt, vergleicht Version und Image, sichert, aktualisiert und prüft die Anmeldeseite. Eine fehlgeschlagene Version versucht sie nicht von selbst erneut.
- **Rückmeldung:** Die öffentliche Seite `/version/` zeigt nur die Versionsnummer, ohne Anmeldung.
- **Notschalter:** Der Betreiber kann die Übernahme jederzeit anhalten.

## Alternativen

- **SSH-Zugang für den Assistenten:** Schon Fehlerausgaben könnten Gesundheitsdaten enthalten. Verworfen.
- **Ein fertiges Aktualisierungsprogramm mit Docker-Zugriff:** kennt weder Migrationen noch Sicherung.

## Konsequenzen

- Schlägt das Ausrollen fehl, sieht der Assistent nur, dass die alte Version weiterläuft.
