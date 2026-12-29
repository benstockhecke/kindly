# ADR-0109: Usability, Übersetzung und Betrieb nach dem Test vom 2026-12-07 (AP 8 und AP 9)

- Status: Angenommen
- Datum: 2026-12-08
- Ergänzt: [ADR-0079](0079-was-ist-neu-und-gefuehrter-einstieg.md), [ADR-0084](0084-usability-pruefung.md)

## Kontext

AP 8 und AP 9 des Auftrags sammeln die übrigen Befunde zur Usability, Übersetzung, Gestaltung und zum Betrieb. Manche lassen sich im Code klar lösen. Andere sind Produktentscheidungen, etwa was die einfache Ansicht weglässt, oder brauchen einen größeren Umbau. Dieses ADR hält fest, was umgesetzt ist und was mit welchem Grund offen bleibt.

## Umgesetzt

### Usability (AP 8)

- **Geführter Einstieg (UXP-02, UXP-09, UXP-16):**
  - Der Einstieg gilt als erledigt, sobald die Pakete gewählt sind. Wer von der letzten Seite in einem neuen Tab zu einer Quelle geht, bekommt ihn nicht noch einmal.
  - Im Einstieg gibt es auch auf dem Laptop kein Menü.
  - Ein Baustein, den nur ein anderes gewähltes Paket mitbringt, erscheint nicht als eigenes Thema; Wechseljahre bringen „Training“ mit, das ist kein Thema der Person.
- **Ein Schalter für Frauengesundheit (FA-03):** Den Bereich im Profil auszuschalten, schaltet auch die Pakete „Zyklus und Schwangerschaft“ und „Wechseljahre“ aus. Sonst blieben ihre Themen sichtbar und führten ins Leere. Dazu kommen eigene Fehlerseiten (ADR-0108).
- **Fachkonten:**
  - Blutdruck steht vorn in der ärztlichen Sicht und in der Sicht für Pflege, systolisch vor diastolisch (FA-07).
  - Schlaf in Stunden und Minuten (FA-08).
  - Auf Tablet und Handy erreicht man „Begleitete Personen“ und „Pakete“ über das Profilmenü (FA-09).
  - „Einnahme: nicht erfasst“ statt eines Strichs (FA-16).
- **Zwei Wochen auf einen Blick (UXP-08):** Die Seite eines Werts sagt oben: „Letzte 14 Tage: im Mittel 6 h 20 min, von 5 h 2 min bis 7 h 40 min“. Dauern stehen dort in Stunden und Minuten.
- **Krisenhilfe auf dem Handy (UXP-13):** Neben dem Rettungsring steht „Hilfe“. Die Nummern im Menü „Mehr“ sind Knöpfe von 44 px.
- **Laborbefund (UXP-15):** Zeilen, die wie ein Wert aussehen, aber keinem bekannten Wert entsprechen, werden genannt („Estradiol, FSH: von Hand eintragen“), statt still zu verschwinden. Die Wartezeit heißt „bis zu einer Minute“.

### Übersetzung (AP 9)

- **„keine“ statt „keiner“ (I18N-08):** Für die Skala „Gedanken, nicht mehr leben zu wollen“ und die zweiten Faktoren in der Verwaltung mit eigenem Kontext.
- **Mails in der Sprache des Empfängers:** Die Nachricht über eine neue Freigabe geht in der Sprache der Person, die sie bekommt. Erinnerungen taten das schon.
- **CSV für deutsches Excel:** Dezimalzeichen der Sprache und eine Byte-Order-Markierung, damit Umlaute und Zahlen richtig ankommen.
- **Zahlen (I18N-02), Katalog (I18N-01):** in ADR-0104.

## Offen, mit Grund

- **CPAP auf dem iPad (UXP-05):** Safari auf iOS kann keinen Ordner wählen. Einzelne Dateien hochzuladen hieße, sie auf dem Server wieder zu einer SD-Karte zusammenzusetzen. Das ist ein eigener Umbau des Datei-Eingangs (ADR-0011). Bis dahin geht es am Rechner oder als ZIP aus der Dateien-App.
- **Informationsarchitektur (FA-12, FA-13, UXP-10):**
  - „Bereich“ in nur einer Bedeutung;
  - Themen überall gleich benannt;
  - eine einfache Ansicht, die wirklich vereinfacht;
  - eine anpassbare Startseite auf dem Handy.
  Das sind Produktentscheidungen über die Struktur, die Ben treffen sollte. Die Empfehlungen stehen in `usability-fach-ia.md`.
- **Fachkonten, weitere Punkte:**
  - Achsen und Bänder an den Verlaufslinien (FA-08, Rest);
  - Einladungsweg und Anrede (FA-10): Siezen oder neutral ist Bens Entscheidung;
  - eine Gastansicht in einfacher Sprache (FA-11);
  - die Anfrage im Widget (FA-14);
  - die Prüfhilfe in der Verwaltung (FA-15);
  - Texte aus Sicht der Fachperson (FA-17).
- **Registrierung (UXP-11, UXP-12):** Automatisch anmelden nach der Bestätigung und eine längere Frist für die erneute Passwortabfrage berühren die Sicherheitsregeln (ASVS). Das gehört zusammen mit Bens Entscheidung zur Anmeldung.
- **Zeitzone je Person, einheitliche Uhrzeit, ngettext überall, Pseudo-Lokalisierung (I18N-03 bis I18N-15):** Die Zeitzone je Person ist ein Umbau aller Einträge; die übrigen Punkte sind Sammelarbeit über viele Vorlagen.
- **Gestaltung (D-02 bis D-07):** Token, Komponenten, Schriftskala, `docs/designsystem.md`, Vertrauenssignale auf der Anmeldeseite und ein Favicon. Diese gehören in einen eigenen Gestaltungsschritt mit Bildschirmfotos und Bens Blick darauf.
- **Betrieb (DB-08 bis DB-11, S-DH5):**
  - Aufbewahrung der Sicherungen;
  - Schlüsselwechsel;
  - Secrets getrennt sichern;
  - Trivy in der CI.
  Das betrifft die Produktion und ihre Sicherungen, die Ben verantwortet. Hinweise stehen in `docs/betrieb.md`.
- **HSTS auf Staging (S-DH3):** Browser wenden HSTS bei IP-Adressen nicht an; Staging läuft über eine IP. Die Produktion setzt HSTS schon.
