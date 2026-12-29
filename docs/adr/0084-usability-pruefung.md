# ADR-0084: Usability-Prüfung und Überarbeitung (2026-12-06)

- Status: Angenommen
- Datum: 2026-12-06

## Kontext

Ben: „Führe einmal eine Usability-Prüfung nach allgemeinen Standards und dem aktuellen Stand der Wissenschaft und Technik durch und überarbeite die aktuelle Version von kindly so, dass diese einheitlich, leicht verständlich und einfach für nicht technikaffine Nutzer nutzbar ist.“

### Wie geprüft wurde

Es gab zwei unabhängige Prüfungen. Beide arbeiteten nur lesend und nur mit synthetischen Konten.

- **Visuell:** Alle Hauptseiten wurden mit Playwright aufgenommen, in 390, 834 und 1024 px Breite, hell und teils dunkel.
  - Dazu kamen Messungen der Tippflächen und eine axe-core-Prüfung nach WCAG 2.2 AA.
  - Maßstäbe: ISO 9241-110 (Grundsätze der Dialoggestaltung), Nielsens 10 Heuristiken, WCAG 2.2 AA, Regeln einfacher Sprache und Mobil-Konventionen (Tippflächen 44 px).
- **Texte und Markup:**
  - Begriffe in allen 3.506 Übersetzungen;
  - Navigation;
  - Formulare und Fehlermeldungen;
  - Barrierefreiheit im HTML;
  - Leerzustände.

## Entscheidung: umgesetzt

### Einheitliche Sprache

- **„du“ überall:** Die 48 Texte der Anmelde-Bibliothek allauth, die „Sie“ sagten, sprechen jetzt mit „du“ (`accounts/translations.py`). Betroffen sind unter anderem die erneute Anmeldung vor dem Verbinden einer Datenquelle, die Zwei-Faktor-Seiten und die Mails.
- **„Zwei-Faktor-Anmeldung“** statt „-Authentifizierung“.
- **„Datenquelle“ statt „Quelle“:** 69 Stellen, wo eine App oder ein Gerät gemeint ist. „Quelle“ bleibt nur für Literaturbelege.
- **Ein Name je Sache:**
  - „Mitbringbogen“ statt „Bericht für die Ärztin“;
  - „Eigene Einträge“ statt „Manuelle Eingaben“ und „Eigene Eingaben“;
  - „Fachkonto“;
  - „Verbindung trennen“ statt „Trennen“ oder „Quelle entfernen“;
  - „Bausteine hinzufügen oder entfernen“ statt „Themen …“.
- **Fachwörter ersetzt:**
  - „Erstimport“ → „Ältere Daten mitholen“;
  - „PHQ-9, GAD-7 und weitere“ → „Kurze Fragebögen zu Stimmung und Angst“;
  - Navy- und Caliper-Formel → „Körperfett aus Umfängen“ bzw. „aus Hautfalten“;
  - „Median“ → „mittlerer Wert“;
  - „Verknüpfung“ → „Zusammengehörende Aufzeichnungen“;
  - Modellnamen auf der Assistent-Seite ausgeblendet.
- **Kein „lade die Seite neu“** mehr in den Widgets.
- **Grammatikfehler** „über deinem Üblicher Bereich“ behoben.
- **Kürzere Krisenkarte** im Assistenten.

### Navigation

- **Reiter auf dem Handy:** Sie brechen in Zeilen um, statt seitlich zu scrollen. Vorher waren auf „Plan“ 4 von 7 Reitern unsichtbar.
- **„Mehr“-Menü:** enthält jetzt immer die Datenquellen und die Notrufnummern (Telefonseelsorge, 112), auch ohne Krisenplan-Baustein.
- **Kalender:** Die Überschrift enthält keine Knöpfe mehr, die die Reiter doppelten.
- **„Meine Themen“:** Ein einzeln eingeschalteter Baustein zeigt sein Thema (Training, Ernährung, Schlafapnoe) und nicht mehr „noch kein Thema“.
- **Geführter Einstieg:** ohne Menüleiste und ohne Chat-Knopf.
- **Tagesrückblick:** Wer die Adresse direkt öffnet, landet im Tagebuch statt auf einer leeren Seite.

### Bedienung und Barrierefreiheit

- **Kontrast im Dunkelmodus:** Weiße Schrift auf hellem Grün hatte 2,4:1. Jetzt steht dunkle Schrift auf dem Akzent (`--on-accent`), auf allen Hauptknöpfen.
- **Tippflächen:**
  - aufklappbare Abschnitte mindestens 44 px;
  - Kästchen 1,3 rem;
  - Schieberegler 44 px;
  - Notrufnummern im Krisenplan als große Knöpfe;
  - Körperkarte größer.
- **Meldungen:** Screenreader sagen sie an (`role="status"`, Fehler mit `role="alert"`).
- **Assistent-Knopf:** hat auf dem Handy einen Namen. Ohne Schlüssel ist er umrandet statt grau, damit er nicht deaktiviert wirkt. Er verdeckt keine Inhalte und kein offenes Menü mehr.
- **Pfeil-Links** (←/→) haben Namen.
- **Fehlende Beschriftungen:** Spannungsgrenzen, Blutdruck-Tag, Fragen im Mitbringbogen.
- **Filter-Chips:** `aria-current` statt `aria-pressed` auf Links.
- **Tagebuch-Regler:** Screenreader sagen „49 / 100“ oder „nicht angegeben“. Die Werte im Kalender zeigen ihre Skala („/100“).
- **Passwortfelder:** „Passwort anzeigen“ an jedem Feld.
- **Medikamente:** „Genommen“ und „Nicht genommen“ sind zwei gleichwertige Knöpfe.

### Leerzustände

- **Werte und Auswertungen:** sagen, was zu tun ist, mit Knöpfen „Wert eintragen“ und „Datenquelle verbinden“.
- **Auswertungen:** nennen jetzt richtig, dass auch eigene Einträge zählen.

## Offen (bewusst nicht in diesem Schritt)

Nachtrag 2026-12-07: alle sechs Punkte erledigt oder geprüft in [ADR-0086](0086-themen-und-funktionen.md).

- **Paket / Thema / Baustein:** Ein Begriffssystem für „Paket“, „Thema“ und „Baustein“ braucht Bens Entscheidung. Vorschlag: Man wählt Themen, ein Thema enthält Funktionen.
- **Fehlermeldungen nach Weiterleitung:** 38 davon verlieren die Eingabe. Sie sollen das Formular mit der Eingabe und der Meldung am Feld wieder zeigen. Das ist eine Überarbeitung vieler Ansichten.
- **Ausführliche Startseite auf dem Handy:** sehr lang (4.600 px). Leere Widgets sollen kleiner werden oder sich ausblenden.
- **Schlafdauer-Kachel:** zeigt je nach Breite einen anderen Wert. Das muss geprüft werden.
- **Zyklus-Kalender:** Barrierefreiheit (Wochentagsköpfe, Farbe allein).
- **Doppelte Wege:** „Dokumente“ und „Bausteine und Pakete“ zusammenführen.
- **Gendern:** einheitlich „deine Ärztin oder dein Arzt“.

## Konsequenzen

- **Neue Texte:** Sie halten sich an die Begriffe oben. Allauth-Texte mit „Sie“ kommen in `accounts/translations.py`.
- **Tests:** `tests/test_usability.py` prüft die wichtigsten Punkte.
- **Kein Ersatz für echte Tests:** Echte Nutzertests mit nicht technikaffinen Menschen und ein Screenreader-Test bleiben vor einer Vermarktung nötig.
