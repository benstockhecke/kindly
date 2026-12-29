# ADR-0122: Einstieg nach Zielgruppe, Nutzung ohne Personenbezug, Name als Einstellung, öffentliche Seiten, Bögen je Fachrichtung

- Status: Angenommen
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Abschnitt 2 (Z0.1 bis Z0.5)

## Kontext

kindly soll neue Zielgruppen ansprechen (Marketingkonzept, MD-01 bis MD-04). Dafür braucht es fünf Grundlagen:
- einen kurzen Einstieg je Thema;
- Zahlen, welche Funktionen genutzt werden, ohne Menschen zu vermessen;
- einen austauschbaren Produktnamen, weil „kindly“ im Umfeld vielfach benutzt ist (MD-04);
- öffentliche Seiten je Zielgruppe;
- einen Mitbringbogen je Fachrichtung.

## Entscheidung

**Z0.1 Einstieg nach Zielgruppe**
- Der Einstieg fragt „Worum geht es dir?“ und zeigt höchstens 6 Themen. Die Reihenfolge folgt den Beta-Themen aus Abschnitt 4.5 (`modules.registry.FEATURED`). Der Betreiber kann sie mit `KINDLY_FEATURED_THEMES` ändern. Der Rest liegt unter „Weitere Themen“.
- `/start/<thema>/` schaltet genau dieses Thema ein:
  - Mit Anmeldung geht ein neues Konto danach direkt zu den Datenquellen.
  - Ohne Anmeldung wird das Thema in der Sitzung vorgemerkt.
- Ohne öffentliche Registrierung funktioniert der Link zusammen mit einem Einladungslink, auf zwei Wegen:
  - `/start/<thema>/?invite=<token>`;
  - `/invite/<token>/?topic=<thema>`.
- Themen hinter einem Betreiberschalter (`core.modules.PACKAGE_SWITCHES`) werden weder angeboten noch per Link gestartet.

**Z0.2 Nutzung ohne Personenbezug**
- Die Tabelle `usage_count` enthält nur Woche, Kennzahl, Schlüssel und Summe. Es gibt keine Spalte, die auf eine Person zeigt; ein Test prüft das.
- **Funktionen:** Der erste Aufruf einer Funktion in einer Woche zählt einmal je Sitzung. Mehrere Geräte einer Person zählen mehrfach. Das ist der Preis dafür, nichts je Person zu speichern.
- **Wöchentliche Kennzahlen:** Die Housekeeping-Routine legt je Pseudonym und Woche einen Auftrag an. Der Worker prüft dann im Kontext genau dieser Person, ob sie eine Datenquelle, eine Freigabe oder Notiz für den Bogen und welche Themen sie hat. Er erhöht nur Summen.
  - `core` importiert dafür keine höhere App. Die Apps melden ihre Fragen über `core.usage.facts` an.
- **Verwaltung:** Die Seite „Nutzung“ braucht das Recht `core.view_usagecount`. Sie zeigt:
  - wie viele Konten nach 4 und 8 Wochen noch aktiv sind, aus Anmeldezeitpunkten berechnet;
  - Datenquelle, Freigabe und Themen je Woche;
  - die genutzten Funktionen.
- Weder die Zeilensicherheit noch eine Rolle wird dafür aufgeweicht.

**Z0.3 Produktname als Einstellung**
- Texte enthalten statt des Namens den Platzhalter `%(brand)s` bzw. `{{ brand }}`.
- Eingesetzt wird der Name dort, wo jede Übersetzung durchläuft: in `gettext` und `ngettext` der Übersetzungsobjekte (`core/brand.py`). So erhalten ihn auch verzögert übersetzte Texte, Pluralformen und Vorlagen.
- Der Name kommt aus `KINDLY_BRAND_NAME`. Technische Namen bleiben: Konzeptcodes `kindly:…`, Domains, Einstellungen.
- Ein Test prüft, dass der Katalog den Namen nur über den Platzhalter enthält. Wo die deutsche Fassung „kindlys“ oder „kindly-Konto“ hatte, ist sie umformuliert.

**Z0.4 Öffentliche Seiten**
- `/fuer/<thema>/` je Zielgruppe und `/fuer/fachleute/` für Fachleute, aus `public/pages.py`.
- Die Seiten haben ein eigenes, schlichtes Layout ohne Skript. Sie setzen kein Cookie und laden nichts von fremden Servern. Die CSP ist dieselbe strenge wie überall; Tests prüfen alle drei Punkte.
- Die Reichweite wird nur als Wochensumme je Seite gezählt (Kennzahl `public`), ohne IP-Adresse und ohne Browser.
- **Warteliste mit Double-Opt-in** (`public_waitlist`, Kontendatenbank):
  - Ohne CSRF-Token, denn der bräuchte ein Cookie. Schutz bieten die Bestätigung per Link, ein für Menschen unsichtbares Feld und ein Limit je Adresse und Stunde. Die Antwort ist immer gleich, sodass niemand erfährt, wer auf der Liste steht.
  - Unbestätigte Einträge werden nach 7 Tagen gelöscht, bestätigte nach einem Jahr. Jede Mail enthält einen Link zum Austragen.
- `recovery` bekommt bewusst keine Seite: Es startet nur gemeinsam mit einer Beratungsstelle (Z10).
- Die Bilder auf den Seiten stammen von synthetischen Personas (`ci/personas/setup.py`).

**Z0.5 Bögen je Fachrichtung**
- `visit/kinds.py` ist ein Register von Bogenarten. Jede hat einen Titel, eine Zeile, für wen sie ist, eine Werteliste, Abschnitte und eigene Zusatzabschnitte.
- Der Bogen zeigt wie bisher nur die eigenen Daten der Person; sie gibt ihn weiter.
- Themen melden ihre Bogenart selbst an. Bisher gibt es „Allgemein“, „Schlaflabor“ (CPAP) und „Gynäkologie“ (Wechseljahre, Z1).

## Alternativen

- **Nutzung je Konto speichern und erst später zusammenfassen:** verworfen. Das wäre ein Nutzungsprofil je Person.
- **Externe Webanalyse (Matomo, Plausible) auf den öffentlichen Seiten:** verworfen. Sie bräuchte ein Skript oder Cookies und einen Drittanbieter.
- **Produktname über ein Suchen-und-Ersetzen der Ausgabe:** verworfen. Das ist zu unscharf (Konzeptcodes, Domains).

## Konsequenzen

- Neue Texte nennen den Namen nur über den Platzhalter. `tests/test_brand.py` hält das fest.
- Das Bildzeichen, das Favicon und `manifest.webmanifest` tragen den Namen weiter fest. Bei einer Umbenennung werden sie ersetzt.
- Die Zählung von Funktionen ist unscharf, weil mehrere Geräte einer Person mehrfach zählen. Die Größenordnung genügt.

## Regulatorik

- **Zweckbestimmung:** unverändert. Die öffentlichen Seiten beschreiben, was kindly tut, und versprechen keine Wirkung. `tests/test_legal_wording.py` prüft sie, auch die Texte von Themen hinter Schaltern. `tests/legal_terms.txt` ist um Wirkversprechen erweitert.
- **Medizinprodukt:** grün. Es kommt keine neue Funktion mit medizinischem Zweck hinzu.
- **Neue Empfänger:** keine. Die Wartelisten-Mail geht wie alle Mails über das bisherige Postfach.
- **Verarbeitungsverzeichnis:** Nr. 14 (Warteliste) und Nr. 15 (Nutzungssummen) sind ergänzt. Die Datenarten-Liste ist nachgeführt.
- **Für die anwaltliche Prüfung** (Abschnitt 4.2):
  - Die öffentlichen Seiten sind Werbung im Sinne des HWG.
  - Das Thema auf der Warteliste kann auf ein Gesundheitsthema hindeuten. Deshalb wird es nur mit Einwilligung (Double-Opt-in) gespeichert und hat eine kurze Frist.
