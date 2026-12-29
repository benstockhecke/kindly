# ADR-0152: Navigation und Seitenmuster der Verwaltung

- Status: Angenommen
- Datum: 2026-12-10
- Ergänzt ADR-0012 (Verwaltung getrennt), ADR-0110 (Design-Review), ADR-0141, ADR-0150, ADR-0151

## Kontext

**Review:** Das Oberflächen-Review der Verwaltung vom 2026-12-10 hat 14 Befunde ergeben (`docs/auftrag-verwaltung-ui-2026-12-10.md`, Messwerte in `docs/verwaltung-ui-2026-12-10/messungen.md`). Einzeln waren die Seiten ordentlich. Als Ganzes folgte die Verwaltung aber keinem Konzept:
- **Menü:** bis zu 20 gleichrangige Links in Entstehungsreihenfolge, ohne Markierung der aktuellen Seite.
- **Handy:** ein stehender Kopf von 246 px.
- **Was Aufmerksamkeit braucht,** stand an vier Orten.
- **Wiederkehrende Aufgaben:** Filtern, Anlegen und Aktionen waren auf jeder Seite anders gelöst.
- **Rot** stand für alles.

**Entscheidungen:** Ben hat die Entscheidungen delegiert. Die Testsitzung hat E1 bis E6 getroffen; diese ADR hält sie fest, dazu, was ich bei der Umsetzung selbst entschieden habe.

## Entscheidung

### E1 Ein Register, sieben Bereiche

`src/accounts/admin_nav.py` ist das einzige Register der Verwaltung. Aus ihm lesen:
- Menü und Markierung der aktuellen Seite (`aria-current`);
- Brotkrumen, `<title>` und die Überschrift der Seiten der ersten Ebene;
- die Zahlen im Menü.

| Bereich | Einträge |
|---|---|
| – | Übersicht |
| Konten | Konten, Einladungen, Fachkonten, Gruppen |
| Angebot | Bausteine und Themen, Medizinische Funktionen, Katalog, Wissen |
| Betrieb | System, Datenquellen (mit Zeitplan), Wartung und Ankündigungen, Mails |
| Sicherheit und Datenschutz | Sicherheitseinstellungen, Protokolle, Datenschutz |
| Rückmeldungen und Nutzung | Rückmeldungen, Nutzung |
| Eigentümer | Rollen, Technische Verwaltung (`/admin/`) |

**Regeln:**
- Jede Seite des Namensraums `administration` gehört zu genau einem Eintrag, als eigene Seite oder als Unterseite (`tests/test_admin_nav.py`). Eine neue Seite ohne Eintrag lässt den Test scheitern; so wächst das Menü nicht wieder ungeplant.
- Ein Eintrag erscheint, wenn das Konto seine Seite öffnen darf. Der Test prüft das für jede vordefinierte Rolle, den Eigentümer und ein Konto ohne Rechte.
- Ein Bereich mit nur einem erlaubten Eintrag zeigt keine Überschrift.
- „Mein Konto“ und „Abmelden“ stehen im Kontomenü rechts oben.
- Menüwort = Überschrift = Titel. Eine Unterzeile darf erklären, z. B. bei „Wissen“: „Was der Assistent aus Studien und Leitlinien gelernt hat“.
- Unterseiten haben eine Brotkrumenzeile „Bereich › Eintrag“ statt der früheren Zurück-Links in zwei Formen.

### E2 Handy

Unter 64 rem gilt:
- **Kopf:** höchstens 56 px, mit Marke, dem aktuellen Menüpunkt und „Menü“. Der Knopf öffnet die ganze, gruppierte Liste; ohne Skript führt der Link auf die Liste (`:target`).
- **Kleine Konten:** Wer höchstens fünf Einträge hat, sieht sie als waagerecht scrollbare Zeile und keinen Menüknopf.

**Annahme:** Verwaltungsarbeit am Handy ist für Notfälle vorgesehen (Abschnitt 7 des Auftrags). Falls Ben das verneint, genügt ein nicht stehender Kopf.

### E3 Übersicht als Arbeitsliste

`src/accounts/attention.py` ist die eine Quelle für das, was Aufmerksamkeit braucht. Jeder Punkt hat:
- eine Stufe;
- einen Text;
- ein Ziel;
- den Registereintrag, zu dem er gehört.

Ein Konto sieht nur Punkte, deren Eintrag es öffnen darf. Apps oberhalb von `accounts` (Bausteine, Wartung) tragen über `core.contributions.admin_attention` bei.

**„Jetzt handeln“** (roter Kasten, nur wenn es etwas gibt):
- Datenpanne ohne Meldung;
- keine oder fehlgeschlagene Sicherung;
- Worker ohne Lebenszeichen;
- Wartungsmodus an;
- DSGVO-Anfrage überfällig;
- Zertifikat läuft ab;
- Frist abgelaufen oder in der letzten Woche.

**„Bald“** (ruhige Liste):
- Fristen in der Vorwarnzeit;
- DSGVO-Anfrage in einer Woche fällig;
- Fachkonten warten;
- Baustein-Änderungen warten auf Freigabe;
- neue Rückmeldungen;
- angehaltene Datenquellen;
- Platte fast voll;
- Kopie außer Haus zu alt.

**Was die Übersicht sonst zeigt:**
- **Menüzahlen:** Die Zahlen im Menü kommen aus derselben Quelle; ein „!“ gibt es nicht mehr.
- **Kacheln:** vier, jede ein Link auf die Liste, die sie zählt: offene Einladungen, aktive Konten ohne zweiten Faktor, gesperrte Konten, wartende Fachkonten.
- **Zustand:** Neu darin sind „Medizinische Funktionen: x von y an“ (entscheidet, ob kindly gerade ein Medizinprodukt ist), „Datenquellen: x angehalten“ und „Zweiter Faktor für alle: Pflicht / keine Pflicht“. Der frühere Block „Sicherheitseinstellungen“ ist in diese Zeile geschrumpft.

### E4 Glossar

| Gilt | Statt |
|---|---|
| Konto, Personenkonto, Fachkonto, Verwaltungskonto | Nutzer, Nutzerkonto, Admin-Konto |
| Passwort | Kennwort |
| zweiter Faktor | MFA, Zwei-Faktor (außer im allauth-Titel „Zwei-Faktor-Anmeldung“) |
| Änderungsverlauf (pro Seite), Audit-Log (gesamt) | Änderungsprotokoll, Änderungshistorie |
| Version | Release |
| Rückmeldung | Bericht, Meldung |
| Eigentümer | alle Rechte, Superuser |

- **Geltungsbereich:** Geändert sind nur die deutschen Texte. Die englischen msgids und gespeicherte Wörter, etwa in Protokollen, bleiben.
- **Test:** `tests/test_admin_patterns.py` liest beide deutschen Kataloge und findet in den Texten der Verwaltung keines der verbotenen Wörter.
- **Kurzfassung:** in `docs/entwicklung.md`.

### E5 Drei Stufen für Aktionen

| Stufe | Darstellung | Bestätigung |
|---|---|---|
| Alltag | Hauptknopf (`button`), Nebenknopf (`button-secondary`) | keine |
| Wirkt auf viele | `button-consequential`: Umriss in Akzentfarbe, Warnzeichen | **eigener Schritt** (`core.administration.confirm_step`): was passiert, wen es betrifft (mit Zahl), Bestätigung durch Eintippen eines Worts aus dem Inhalt; die Passwortabfrage bleibt |
| Zerstört | roter Textlink (`link-button danger`) | wie bisher: Häkchen „endgültig“ oder die Rückfrage von `confirm.js` |

**Aktionen, die auf viele wirken, und ihr Wort:**

| Aktion | Wort |
|---|---|
| Not-Aus | „NOT-AUS“ |
| medizinische Funktion einschalten | „EINSCHALTEN“ |
| medizinische Funktion für alle | „FÜR ALLE“ |
| Wartungsmodus einschalten | „WARTUNG“ |
| Datenquelle für alle anhalten | der Name des Dienstes |
| Freigabepflicht ein- oder ausschalten | „FREIGABE“ |
| Baustein oder Thema zurückziehen, deaktivieren oder löschen | sein Name (ersetzt das Häkchen „Bestätigen“) |
| medizinische Funktionen einer Gruppe ändern | der Name der Gruppe |

**Regeln:**
- **Groß- und Kleinschreibung** zählt nicht.
- **Falsches Wort:** Es ändert nichts und sagt das.
- **Rot nur für „du musst handeln“:**
  - Neu ist Ocker für „bald“ (`badge--soon`, mindestens 4,5:1 in beiden Schemata; `ci/design/check.py` misst es).
  - „Neu“ bei Rückmeldungen und „gesperrt“ sind jetzt neutral.
  - „Zu prüfen“, „Identität nicht geprüft“, „heikel“ und fehlgeschlagene Anmeldungen sind jetzt Ocker.
  - Eine Frist ist erst in ihrer letzten Woche rot.
  - Die Zuordnung steht als Tabelle in `core.administration.STATE_LEVELS`.

**Weitere Änderungen:**
- „Anhalten“ einer Datenquelle ist kein aufklappbarer Text mehr, sondern ein Knopf.
- Eine geplante Ankündigung wird „abgesagt“, nicht „jetzt beendet“.
- „Gruppe löschen“, „Entfernen“ von Mitgliedern und „Link für ein neues Passwort senden“ sind rote Textlinks.

### E6 Seitenmuster und Breiten

Die drei Muster liegen als Vorlagen unter `templates/administration/_page/`:
- **Liste** (`list.html`, 64 rem):
  - Kopf mit Überschrift und rechts der Hauptaktion (`.page-actions`), darunter ein Satz;
  - eine Filterleiste (`tabs.html`: Zustände als Reiter mit Zahl, der aktuelle sichtbar markiert, Suche und weitere Filter daneben);
  - Tabelle;
  - Blättern mit 50 je Seite (`pager.html`, „1–50 von 120“). Die stillen Grenzen von 200, 300 und 500 Einträgen sind weg.
- **Detail** (`detail.html`, 64 rem): Brotkrumen, Überschrift, Steckbrief, Abschnitte, **ein** Abschnitt „Aktionen“ nach Folgen sortiert, der Verlauf zuletzt.
- **Formular** (`form.html`, 40 rem): eigene Seite, „Speichern“ und „Abbrechen“ unten links. Anlegeformulare stehen nicht mehr über oder unter Listen. Eigene Seiten haben deshalb jetzt:
  - der neue Einladungslink;
  - die neue Frist;
  - die neue Gruppe.

**Weitere Änderungen:**
- **Alle Seiten** beginnen an derselben linken Kante, rechts der Seitenleiste.
- **Katalog:** Suche nach Name und Code, Bereich als Auswahl, Reiter „alle / mitgeliefert / eigene“. Er ist bei 1440 px statt 18.444 px etwa 3.950 px hoch.
- **Rollen:** eine Zeile je Rolle. Die Rechte stehen auf der Rollenseite, „Löschen“ und „Kopieren“ dort unter „Aktionen“.
- **Kontoseite:**
  - Die Rollen stehen in einer kompakten Tabelle; das Feld „bis“ erscheint erst, wenn die Rolle angekreuzt ist (CSS `:has`).
  - „Ansicht“ und „Rückmeldungen“ entfallen bei Verwaltungskonten.
- **Zeitplan:** Er steht in der Tabelle der Datenquellen, in einer Spalte „Intervall“ mit „Ändern“. Die Seite mit elf Einzelfeldern ist zwei kleinen Formularen gewichen: eines für alle Dienste und die Stunde der Analysen, eines je Dienst (`?source=`).
- **Schrift:** Erklärtexte in der Verwaltung haben 15 px. Kleiner sind nur Zusätze wie Codes, Zeiten in Tabellen und Abzeichen.

### Passwortabfrage nur beim Handeln (VUI-10)

- **Ohne frische Passwortabfrage zu öffnen** (`reauthentication_required(allow_get=True)`): Sicherheitseinstellungen, Einladungen, Rollenseiten und Zeitplan. Speichern fragt wie bisher.
- **Einladungslinks:**
  - In der Liste und auf der Detailseite steht kein Link mehr.
  - „Link anzeigen“ (POST) fragt nach dem Passwort.
  - Nach dem Anlegen wird der Link einmal gezeigt.
- **Unverändert:** Dass allauth die frische Anmeldung nicht als Bestätigung zählt, bleibt; das zu ändern wäre ein Eingriff in Bibliotheksinterna.

### Kleinigkeiten (VUI-11 bis VUI-13)

- **Rückmeldungen** nennen die Seite mit ihrem Namen aus dem Register der Nutzerseiten („Meine Daten › Schlaf“), den Pfad als Tooltip. `modules.nav` liefert den Namen über `core.contributions.page_title`.
- **„Mein Konto“ eines Verwaltungskontos** hat kein Profilbild und keine Zeitzone für Erinnerungen mehr, und keinen Satz für Personen.
- **Medizinische Funktionen:** Einleitung und Tabelle sagen jetzt dasselbe: „Für alle“ hier oder Gruppen auf deren Seite.
- **Katalog:** Zahlen ohne „,0“ und mit Tausenderpunkt („0 – 1.440“).
- **Bausteine:**
  - Die Seitenliste steht hinter „Technische Angaben“.
  - Der Knopf heißt „Freigabe durch ein zweites Konto einschalten“.

### Was ich bei der Umsetzung selbst entschieden habe

- **Handy-Kopf:** Er nennt den aktuellen Menüpunkt (z. B. „Datenschutz“), nicht den Bereich („Sicherheit und Datenschutz“). Der Punkt sagt mehr und passt auf 390 px.
- **Protokolle:** Die Seite „Protokolle“ verlangt jetzt eines der drei Protokoll-Rechte. Ohne sie war sie eine leere Seite. Damit zeigt das Menü genau die Seiten, die sich öffnen lassen.
- **„Wen es betrifft“ bei Bausteinen:** Hier steht keine Zahl, denn Bausteine werden je Person bewusst nicht gezählt (`in_use` gibt nur ja oder nein). Bei Themen steht die letzte Wochensumme (ADR-0122), bei angehaltenen Diensten die letzte Wochenzählung der Verbindungen.
- **Sicherheitsprotokoll:** Die Filterleiste hat die Reiter „alle / falsches Passwort / falscher Code“. Die übrigen Ereignisse stehen in der Auswahl daneben.
- **Systemseite:** Sie zeigt jetzt auch den Worker. Die Warnung „kein Lebenszeichen“ führt dorthin.
- **Alte Adresse für neue Gruppen:** Ein POST auf die Gruppenliste legt weiter eine Gruppe an (für alte Formulare und Tests). Wer das Recht nicht hat, bekommt weiter 403.
- **„Zerstört“:** Für Löschen bleibt die vorhandene Bestätigung (Häkchen oder Rückfrage). Eine eigene Bestätigungsseite für jedes Löschen hätte die Bestätigung gewöhnlich gemacht. Das widerspricht E5.

## Alternativen

**Verworfen in E1 bis E6:**
- Aufklappmenüs im Kopf: versteckt und vom Hovern abhängig.
- Eine alphabetische Liste.
- Eine Tabbar unten wie bei den Nutzerseiten: Es gibt bis zu 20 Ziele.
- Ein Dialog „Wirklich?“: gewöhnt schnell und ist auf dem Handy schlecht bedienbar.

**Für den Katalog verworfen:** Die 18 Bereiche als Reiter. Sie brachen in sieben Zeilen um. Als Auswahl bleibt die Filterleiste eine Zeile.

## Begründung

Die Literatur steht im Auftrag, Abschnitt 3 und 5; die Noten der Quellen in `~/projekte/kindly-verwaltung-ui-2026-12-10/evidenz.md`. Kurz:
- **Breit, aber geordnet** schlägt tief: Paap & Roske-Hofstrand 1986, Larson & Czerwinski 1998.
- **Bezeichnungen tragen die Suche:** Pirolli & Card 1999.
- **Versteckte Navigation** wird seltener genutzt: NN/g 2016.
- **Gleichförmige Hinweise** werden übergangen: van der Sijs 2006, Ancker 2017.
- **Nur Bestätigungen mit Bezug zum Inhalt** bleiben wirksam: Bravo-Lillo et al. 2014.

## Konsequenzen

- **Neue Seite:** Wer eine Seite der Verwaltung hinzufügt, trägt sie in `admin_nav.py` ein. Sonst scheitert der Test.
- **Neuer Warnpunkt:** Wer etwas hinzufügt, das Aufmerksamkeit braucht, liefert einen `attention.Item` mit Stufe und Eintrag.
- **Abnahmen:**
  - **Browser** (`ci/design/check.py`, im CI mit zwei synthetischen Verwaltungskonten aus `ci/a11y/setup.py`): genau ein markierter Menüeintrag, Menüwort = Überschrift, eine linke Kante, 1024 px und 640 px, `.page-actions` auf Listen, ein sichtbar markierter Reiter je Filterleiste, Katalog unter 4.000 px; am Handy Kopf bis 64 px auch nach dem Scrollen und die Überschrift oberhalb von 120 px; Ocker mit mindestens 4,5:1.
  - **Pytest:** `tests/test_admin_nav.py`, `tests/test_admin_overview.py`, `tests/test_admin_patterns.py`.
- **Angepasste Funktionstests:**
  - Sie tippen jetzt das Wort: Not-Aus, Wartung, Anhalten, Bausteine, Gruppen.
  - Der Zeitplan hat zwei Formulare.
  - Der Einladungslink steht nach dem Anlegen.

  Die Rechte-Tests sind unverändert.
- **Was nur Ben tun kann:**
  - ein Durchgang von 15 Minuten mit fünf Aufgaben (Auftrag, Abschnitt 7);
  - entscheiden, ob Verwaltungsarbeit am Handy vorgesehen ist.

## Regulatorik

- **Zweckbestimmung, MDR:** nicht berührt.
- **Medizinische Funktionen:** Die Übersicht zeigt jetzt, ob welche an sind, und das Einschalten braucht einen eigenen Bestätigungsschritt. Beides stützt die Abgrenzung Wellness/Medizinprodukt (ADR-0145).
- **DSGVO:**
  - keine neuen Daten, keine neuen Empfänger;
  - Einladungslinks werden seltener angezeigt;
  - die Übersicht nennt keine Person.
