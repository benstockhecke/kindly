# ADR-0103: Einwilligung, Datenschutzerklärung und Impressum

- Status: Angenommen
- Datum: 2026-12-08
- Ergänzt: [ADR-0072](0072-betrieb-beta.md), [ADR-0083](0083-assistent.md)

## Kontext

Der Gesamttest vom 2026-12-07 (AP 1; Befunde R-01, R-02, R-03, R-13, R-25) hat festgestellt: Die Produktion verarbeitet Gesundheitsdaten ohne Datenschutzerklärung, ohne die ausdrückliche Einwilligung nach Art. 9 Abs. 2 lit. a DSGVO und ohne Impressum. Der Assistent übermittelt in die USA, und seine Bereiche waren vorausgewählt. Laut EuGH (Planet49) ist eine Vorauswahl keine Einwilligung.

Der Auftrag legt fest: Seiten, Einwilligung bei der Registrierung und für bestehende Konten beim nächsten Besuch, Entwürfe für VVT, DSFA und AV-Liste, Assistent ohne Vorauswahl und mit eigenem Einwilligungsschritt, Altersgrenze 16.

## Entscheidung

1. **Datenschutzerklärung** (`/privacy/`) und **Impressum** (`/imprint/`), öffentlich, ohne Anmeldung, auf jeder Seite in der Fußzeile verlinkt, auch auf Anmeldung und Registrierung.
   - Der Text ist deutsch und rechtlich maßgeblich. In anderen Sprachen steht ein Hinweis darüber.
   - Name, Anschrift, E-Mail und Telefon des Betreibers kommen aus `KINDLY_OPERATOR_*` in der Umgebung. Fehlt eine Angabe, steht dort eine gelb markierte Lücke, nie eine leere Stelle.
   - Der Text ist als „Entwurf, nicht anwaltlich geprüft“ gekennzeichnet.
2. **Einwilligung in die Kernverarbeitung** für persönliche Konten:
   - Eigener Schritt `/consent/` mit zwei Häkchen, keins vorausgewählt: Gesundheitsdaten und Mindestalter 16 (Art. 8 DSGVO; Deutschland hat 16 behalten).
   - Gespeichert werden Version (`CONSENT_VERSION`) und Zeitpunkt am Konto. Eine neue Version fragt erneut.
   - Bis dahin erreicht die Person nur: diesen Schritt, Datenschutzerklärung, Impressum, Export, Kontolöschung und Abmelden. Damit speichert kindly ohne Einwilligung nichts über das Web. Ohne Menü und ohne Chat, damit keine Links ins Leere führen.
   - Bestehende Konten werden beim nächsten Besuch gefragt.
   - **Widerruf** = einzelne Bereiche oder das Konto löschen. Das ist so einfach wie das Einwilligen.
   - Fach- und Verwaltungskonten werden nicht gefragt. Sie haben keine eigenen Gesundheitsdaten.
3. **Assistent** (R-03):
   - Keine Vorauswahl der Bereiche, „Darf sich von selbst melden“ ist anfangs aus.
   - Eigener Einwilligungsschritt oben auf seiner Seite, offen statt eingeklappt: was an wen geht, USA, Zugriff durch Behörden, Speicherung beim Anbieter, Widerruf. Grundlage Art. 9 Abs. 2 lit. a und Art. 49 Abs. 1 lit. a.
   - Version und Zeitpunkt werden gespeichert. Ohne Einwilligung antwortet `send` mit 409, und der Assistent-Prozess schickt nichts ab, auch wenn eine Nachricht schon wartet.
   - Bestehende Einstellungen behalten ihre Bereiche, müssen aber einwilligen.
4. **Entwürfe** in `docs/recht/`: Verzeichnis der Verarbeitungstätigkeiten, DSFA, Liste der Auftragsverarbeiter und Empfänger. Lücken für Ben sind markiert.

## Alternativen

- **Einwilligung in der Registrierungsmaske:** Konten entstehen über Einladungen, Registrierung und Konten verschiedener Wege. Ein eigener Schritt nach der Anmeldung erfasst alle, auch bestehende.
- **Einwilligung je Modul** für besonders schützenswerte Bausteine (Psyche, Drang, Frauen- und Männergesundheit): vom Testbericht empfohlen, aber nicht im Auftrag. Die Kern-Einwilligung deckt alle Gesundheitsdaten; das Paket „Anspannung“ hat schon eine eigene. Vor der Vermarktung mit der Anwältin klären.
- **Ab 18 statt 16:** Der Testbericht empfiehlt 18, der Auftrag legt 16 fest. Umsetzung nach Auftrag; die Frage gehört zu den anwaltlichen Fragen.

## Folgen

- Ben muss `KINDLY_OPERATOR_NAME`, `…_ADDRESS`, `…_EMAIL` in der Produktion setzen. Bis dahin zeigen die Seiten markierte Lücken.
- Nach dem Release sieht jede Person, auch Ben, beim nächsten Besuch den Einwilligungsschritt. Der Assistent fragt ebenfalls einmal.
- **Grenze:** Der Worker holt Daten aus schon verbundenen Quellen weiter ab, auch bevor eine bestehende Person einwilligt. Er hat bewusst keinen Zugriff auf die Konten-Datenbank (ADR-0008). Neue Verbindungen sind ohne Einwilligung nicht möglich.
- Tests: `tests/test_legal.py`, neuer Test in `tests/test_assistant.py`.
