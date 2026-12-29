# ADR-0059: Navigation nach Aufgaben, kleines Designsystem

- Status: Angenommen (Ben 2026-12-04: „setze alles nach deinen Empfehlungen um“); teilweise ersetzt durch [ADR-0119](0119-menue-daten-auswertungen-plan.md)
- Datum: 2026-12-04
- Geändert durch: [ADR-0119](0119-menue-daten-auswertungen-plan.md)

## Kontext

Die UI-Prüfung vom 2026-12-04 hat gezeigt:
- Das Menü mischte Themen und Orte und hatte keine Anker.
- Eintragen war an acht Stellen möglich, Wichtiges lag auf Unterseiten, Teilen im Profilmenü.
- Auf dem Handy brach das Menü auf drei Zeilen um.
- Es gab vier Knopfarten ohne Rangordnung.
- Feldrahmen hatten etwa 1,3:1 Kontrast, Klickflächen waren unter 24 px, Schrift 11–12 px.

Grundlage für die Entscheidung:
- Informationsarchitektur nach Aufgaben (Card Sorting, NN/g);
- Hick-Hyman-Gesetz und 3–5 Ziele auf dem Handy (Material Design);
- schrittweise Offenlegung;
- Icons mit Wort (Wiedenbeck 1999, NN/g);
- WCAG 2.2 (1.4.11, 2.5.8);
- Safety Planning nach Stanley und Brown: Der Krisenplan muss sofort greifbar sein.

## Entscheidung

1. **Fünf Orte nach Aufgaben**, jeweils mit Icon und Wort; die aktive Seite ist hervorgehoben:

   | Ort | Inhalt |
   |---|---|
   | Heute | Startseite |
   | Verlauf | Werte, Tagebuch, Schlaf, Training, Ernährung, Labor, Zyklus, Fragebögen, Dokumente, Ziele, Analysen (nur ausführliche Ansicht) |
   | Plan | Woche, Aufgaben, Erinnerungen |
   | Hilfen | Skills und Atemübung, Aktivitäten, Krisenplan, Medikationsplan, Mitbringbogen, Notfallpass |
   | Menschen | Adressbuch, meine Freigaben, „mit mir geteilt“ samt Vertretung, Notizen für die nächste Stunde |

   - Die Reiter jedes Orts erscheinen nur, wenn ihr Modul an ist (`modules/nav.py`).
2. **＋ Eintragen** ist immer sichtbar. Es führt zu einer Seite mit großen Kacheln für alles, was man festhalten kann, gefiltert nach Modulen.
3. **„Hilfe in der Krise“** steht in der Kopfzeile, sobald das Modul Krisenplan an ist. Der lange Hilfe-Text auf jeder Psyche-Seite wurde zu einer Zeile.
4. **Auf dem Handy** gibt es eine untere Leiste: Heute · Verlauf · ＋ · Plan · Mehr (Hilfen, Menschen, Module).
5. **Das Profilmenü** enthält nur noch Module und Pakete, Datenquellen, Ansicht, Profil, Sicherheit, Daten und Abmelden.
6. **Was wegfällt:** die Mappe (jetzt Hilfen, Verlauf und Menschen), die Psyche-Übersicht (jetzt Verlauf → Tagebuch, die Notizen unter Menschen) und die Menüpunkte „Analysen“ und „Manuelle Eingaben“ (jetzt Reiter bzw. Eintragen). Alte Adressen leiten um.
7. **Designsystem:**
   - Feldrahmen mit mindestens 3:1 Kontrast (`--border-field`);
   - Klickflächen ab 24 px, in der unteren Leiste 44 px;
   - Schrift mindestens 13 px;
   - Löschen und Entfernen rot und mit Rückfrage (`confirm.js`);
   - dezente Farben je Bereich als Token;
   - die Icons aus ADR-0058.

## Alternativen

- **Ordnung nach Themen** (Psyche, Frauengesundheit … als Hauptpunkte): Das wächst mit jedem Modul, und Aufgaben wie „eintragen“ zerfallen über die Themen. Abgelehnt.
- **Ein Menü-Knopf (Hamburger) auch am Desktop:** Er versteckt die Orte und verschlechtert die Auffindbarkeit (NN/g). Abgelehnt.

## Konsequenzen

- Die Struktur sollte mit einem Tree-Test (8–10 Aufgaben, 5–10 Personen) und einem kurzen Nutzertest geprüft werden. Das ist ein offener Punkt für Ben.

## Nachtrag 2026-12-05: Reiter passen aufs Tablet

Auf dem iPad stand der Reiter „Analysen“ unsichtbar rechts außerhalb der Reiterleiste, weil die Leiste bis 960 px seitlich gewischt wurde. Ben hat entschieden:

- **Tablet:** Bis hinunter auf 600 px brechen die Reiter in eine zweite Zeile um.
- **Handy:** Die Leiste wird weiter gewischt. Solange seitlich noch etwas kommt, blendet der Rand aus, und der aktuelle Reiter rückt beim Laden ins Bild (`static/js/tabs.js`).
- **Verlauf:** Der Verlauf ist aufgeräumt. „Ziele“ und „Analysen“ sind ein gemeinsamer Reiter **„Auswerten“**, darunter schaltet eine kleine zweite Zeile zwischen „Analysen“ und „Ziele und Selbstversuche“ um. In der einfachen Ansicht gibt es dort nur die Ziele.
- **Plan:** „Dokumente“ steht jetzt unter Plan.

Umgesetzt ist das über das neue Feld `subs` an `Tab` in `modules/nav.py`.

## Nachtrag 2026-12-05 (2): Verlauf in drei Reitern derselben Ebene

Ben fiel auf, dass die Reiter des Verlaufs auf verschiedenen Ebenen lagen. „Werte“ ist eine Übersicht über alles, Schlaf, Training, Ernährung und Labor sind Ausschnitte daraus, und Tagebuch, Fragebögen und Auswerten sind jeweils etwas Eigenes. Deshalb hat der Verlauf jetzt drei Reiter, jeder mit einer kleinen zweiten Zeile:

- **Werte** (was gemessen wurde): Übersicht · Schlaf · Training · Ernährung · Labor
- **Meine Einträge** (was du selbst einträgst): Tagebuch · Fragebögen
- **Auswerten** (was kindly daraus macht): Analysen · Ziele und Selbstversuche

Die Links „← Meine Werte“ auf den Unterseiten entfallen, weil die zweite Zeile ihre Aufgabe übernimmt.

Auf der Startseite wurden außerdem Kacheln auf dem Tablet abgeschnitten. Die Zeilen des Rasters wachsen jetzt mit dem Inhalt, solange man die Seite nicht anordnet. Das Datumsfeld der Schnelleingabe bleibt in seinem Rahmen, und der Vergleich heißt kürzer „ggü. deinem Median“.

## Nachtrag 2026-12-05 (3): „Meine Einträge“ mit allen eigenen Einträgen

Ben erwartete unter „Meine Einträge“ alle Einträge, die er von Hand gemacht hat, nicht nur das Tagebuch. Deshalb gibt es jetzt **Alle Einträge** als erste Seite des Reiters (`health/journal.py`).

- **Was die Liste enthält:** alle Rohdaten der Quelle „kindly“ (Befinden, Messwerte, Frauengesundheit, Fragebögen, Übungen, Labor) und dazu die Medikamenteneinnahmen. Das Neueste steht oben, gruppiert nach Tagen.
- **Jede Zeile** zeigt, was der Eintrag enthält, und führt dorthin, wo er eingetragen wurde.
- **Zusammenfassen:** Ein Zeitpunkt ist eine Zeile, auch wenn er intern mehrere Datensätze hat (ein Tagebucheintrag je Thema, eigene Werte je Bereich).
- **Filter** erscheinen nur für Arten, zu denen es im Zeitraum Einträge gibt.
- **Zeitraum:** Die Liste zeigt jeweils 14 Tage. „Ältere Einträge“ blättert zurück.
- Die Teil-Datensätze Notiz, Einzelantworten und Sicherheitsfrage erscheinen nicht als eigene Zeilen.

## Nachtrag 2026-12-05 (4): Tagebuch ohne eigene Reiterzeile

Das Tagebuch hatte unter dem Verlauf eine dritte Navigationsebene (Heute · Verlauf · Wochenkarte), und „Heute“ führte dort zum Eintragen. Ben hat entschieden: Eingetragen wird nur noch über „+ Eintragen“. Unter „Meine Einträge“ steht die Wochenkarte jetzt in der zweiten Zeile:

Alle Einträge · Tagebuch · Wochenkarte · Fragebögen

Der Baustein `mind/_diary_nav.html` entfällt. Auf der Eingabeseite führt „Alle Tage im Kalender“ weiter zum Verlauf.
