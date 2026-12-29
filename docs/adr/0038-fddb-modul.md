# ADR-0038: fddb-Modul über die Tagebuchseite, optional und mit geschützter Anmeldung

- Status: Angenommen
- Datum: 2026-12-03

## Kontext

Ben möchte Ernährungsdaten aus fddb. Es gibt keine offizielle Schnittstelle (Recherche: [quellen/fddb.md](../quellen/fddb.md)). Ben hat Option B gewählt: Abruf der Tagebuchseiten mit der Anmeldung der Person, für alle Nutzer, als optionales Modul mit Hinweis auf die Gefahren. Jede Person entscheidet selbst. Benutzername und Passwort sollen gut abgesichert sein.

## Entscheidung

- **Modul `sources/fddb`** mit dem Datentyp „Ernährungstagebuch“ (Bereich Ernährung).
  - Je Tag ein Rohdatensatz: alle Einträge (Name, Menge, Uhrzeit, Mahlzeit, kcal, Fett, Kohlenhydrate, Eiweiß) und die Tagessummen samt Zucker, Ballaststoffen, Alkohol und Salz.
  - Daraus werden die Tageswerte „Energieaufnahme“, Fett, Kohlenhydrate, davon Zucker, Eiweiß, Ballaststoffe, Alkohol und Salz. Herkunft „App“.
  - „Energieaufnahme“ ist bewusst das Gegenstück zum „Energieverbrauch“ (ADR-0036).
- **Abruf:**
  - In Zeitfenstern von 7 Tagen; die letzten 2 Tage werden immer neu gelesen.
  - Höchstens eine Seite alle 2 Sekunden.
  - Der laufende Tag zählt in Analysen erst, wenn er vorbei ist.
  - Ein Tag, der leer geworden ist, wird als gelöscht markiert.
- **Lesen ohne neue Abhängigkeit:**
  - Ein kleiner Leser auf Basis von `html.parser` aus der Standardbibliothek.
  - Spalten werden nach Überschrift gesucht.
  - Passt die Summe der Einträge nicht zur Tagessumme, oder fehlt etwas Erwartetes, bricht der Abruf mit „Seite geändert“ ab. Nie werden falsche Zahlen gespeichert.
- **Optional, mit Zustimmung:**
  - Die Modulseite zeigt einen Risikohinweis.
  - Beim Verbinden gibt es einen ausführlichen Hinweis (AGB, mögliche Kontosperre, Verlässlichkeit, Passwort, Beenden) und ein Pflicht-Häkchen „auf eigenes Risiko“.
  - Der Betreiber kann das Modul mit `KINDLY_SOURCE_FDDB=false` ganz abschalten.
- **Schutz der Anmeldung:**
  - **Verschlüsselt mit HPKE** für den Abrufprozess, gebunden an Person und Verbindung (ADR-0006). Die Webanwendung kann nur verschlüsseln, nie entschlüsseln; die Verwaltung sieht nichts.
  - **Eingabe** nur nach erneuter Anmeldung bei kindly. Das Passwort wird nie zurück in die Seite geschrieben, auch nicht nach einem Fehler.
  - **Gesendet** nur per HTTPS an `fddb.info`. Weiterleitungen werden nicht verfolgt, damit Passwort und Sitzungscookie nicht an einen anderen Server gelangen.
  - **Sitzungscookie** nur im Arbeitsspeicher des Abrufprozesses.
  - **Protokolle** enthalten keine Anfragen und keine Seiten; Fehler tragen nur einen Statuscode. Ein Test prüft, dass weder Passwort noch Benutzername im Log stehen.
  - **Das Konto** erkennt kindly an einem Hash des Benutzernamens, nicht am Namen.
  - **Trennen** löscht die gespeicherte Anmeldung sofort.
  - **Hinweis an die Person:** Sie soll ein eigenes Passwort nur für fddb verwenden.

## Alternativen

- **CSV-Upload (A):** ohne Risiko, aber von Hand und ohne Mikronährstoffe. Ben hat sich dagegen entschieden; als Ergänzung bleibt der Weg möglich.
- **Fremdwerkzeug fddb-exporter:** Seine Lizenz (Commons Clause) verbietet kommerzielle Nutzung, es sendet Telemetrie und braucht etwa 1 GB RAM. Verworfen.
- **Über Health Connect oder Apple Health:** braucht eine App auf dem Handy und fddb Premium und liefert nur Tagessummen. Verworfen.
- **BeautifulSoup als Parser:** bequemer, aber eine neue Abhängigkeit. Die Standardbibliothek reicht.

## Folgen

- **Das Modul kann jederzeit brechen,** wenn fddb seine Seite ändert. Die Person sieht dann „Seite geändert“, und kindly muss angepasst werden.
- **Rechtliches Risiko trägt jede Person für ihr Konto.** Vor einem kommerziellen Betrieb von kindly braucht es eine schriftliche Zustimmung von fddb. Dieser Punkt steht in `stand.md` und gehört zu der Erinnerung vor einer Kommerzialisierung, wie die Logo-Rechte.
- **Kein Logo:** Die Kachel zeigt die Anfangsbuchstaben, bis ein Logo hinterlegt ist.

## Nachtrag 2026-12-18: Eine verlorene Sitzung stoppt den Abruf nicht mehr

Ben: „Der fddb-Abruf ist noch immer gestört.“ In einer Installation lief der Abruf, in einer anderen nicht.

- **Ursache:** Vom 08.12. bis 16.12. verlor die Netzschicht jedes Cookie (Nachtrag v0.63.2, `core/net.py`). Jede Anmeldung bei fddb schien danach abgemeldet. Das galt als „Anmeldung abgelehnt“ (`AuthError`) und setzte die Verbindung auf „braucht Aufmerksamkeit“. In diesem Zustand ruft kindly nie wieder ab, bis jemand „Erneut prüfen“ drückt. Die Korrektur vom 16.12. erreichte die festhängende Verbindung deshalb nie.
- **Geprüft und verworfen:** Dass sich zwei Installationen mit demselben Konto gegenseitig abmelden. Zwei gleichzeitige Sitzungen bleiben beide angemeldet.
- **Abgelehnt** heißt jetzt nur: fddb zeigt nach dem Absenden wieder sein Anmeldeformular (eine angenommene Anmeldung leitet weiter, 302), oder es antwortet mit 401/403.
- **Eine Sitzung, die nach angenommener Anmeldung nicht hält** (`SessionLost`), ist vorübergehend. kindly versucht es mit wachsenden Pausen weiter, die Seite zeigt den Hinweis und die Zahl der Versuche. Die Verbindung bleibt verbunden.
- **Selbstheilung:** Die Migration `sources.0027` setzt alle Verbindungen mit „braucht Aufmerksamkeit“ einmal auf „wird geprüft“. Der Worker prüft jede einmal. Ein abgelehntes Passwort stoppt wieder. Das hilft auch anderen Quellen mit Sitzung, die der Cookie-Fehler gestoppt hatte.
