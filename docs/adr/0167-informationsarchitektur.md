# ADR-0167: Informationsarchitektur

- Status: Angenommen
- Datum: 2026-12-12
- Grundlage: `docs/auftrag-struktur-navigation-2026-12-12.md` (Review mit Bens Bildschirmfoto; Ben: „Die Menüaufteilung rechts ist ziemlich voll geworden. Optimiere die Struktur.“ Die Entscheidungen E1–E11 sind delegiert.)
- Ersetzt:
  - ADR-0059 Punkt 4 und 5 (Leiste, Profilmenü);
  - ADR-0086 „Ein Weg je Ziel“, soweit es Themen und Funktionen und Datenquellen betrifft;
  - die Zeile „Telefon“ in ADR-0119;
  - die Menünotizen vom 2026-12-07 in `modules/nav.py`.
- Bleibt: die fünf Orte nach Aufgaben (ADR-0059) und die Aufteilung Daten / Auswertungen / Plan (ADR-0119).

## Kontext

„Mehr“ hatte 12 Einträge ohne Gliederung. Am Desktop lagen Medikamente, Unterlagen und Menschen hinter dem Profilbild. Ungelesene Nachrichten waren nur in geschlossenen Menüs zu sehen. Im Kopf hieß der Krisenplan „Hilfe“. Einstellungen lagen an vier Stellen, und mehrere Seiten gehörten zu keinem Ort (Befunde IA-01 bis IA-14 im Auftrag).

## Entscheidung

Eine Regel für alle Menüs: jede Stelle enthält nur eine Art von Inhalt.

| Stelle | Enthält nur |
|---|---|
| Hauptmenü / Leiste unten | die häufigsten Orte |
| „Mehr“ (Handy **und** Desktop) | die übrigen Orte und Hilfen, in Gruppen: Bereiche · Hilfe · Einstellungen · Krisennummern |
| Kopf rechts | was Aufmerksamkeit braucht: Nachrichten mit Zahl, Krisenhilfe, „Fehler melden“ (Beta), Profilbild |
| Profilmenü | nur das Konto: Name und Rolle, Rolle wechseln, Einstellungen, Ansicht, Abmelden |
| Einstellungen | alles, was man einmal einrichtet |

- **E1 Profilmenü nur für das Konto**, für Person, Fachkonto und Angehörigenkonto gleich. „Themen zum Empfehlen“ und „Praxis und Team“ stehen in den Einstellungen unter „Praxis“.
- **E2/E3 „Mehr“ ist ein Baustein** (`includes/nav_more.html`), am Handy in der Leiste, am Desktop am Ende der Zeile. Am Desktop lässt er weg, was schon in der Zeile steht. Liegt die Seite unter „Mehr“, ist „Mehr“ markiert (am Handy mit Punkt) und der Eintrag darin trägt `aria-current`.
- **E4 Nachrichten im Kopf:** Symbol mit Zahl, sobald eine Freigabe Nachrichten erlaubt oder es eine Nachricht gibt (eine Abfrage, `sharing.messages.has_conversations`). `/sharing/messages/` ist ein eigener Ort `messages` ohne Menüzeile; markiert ist dann das Symbol.
- **E5 Medikamente und Nahrungsergänzung sind ein Ort** „Medikamente“ mit zwei Reitern. Der fachliche Unterschied bleibt: eigener Reiter, eigene Liste, eigene Überschrift. Das weicht von Bens Notiz vom 2026-12-07 ab. **Ben hat es am 2026-12-12 bestätigt.**
- **E6 „Krisenhilfe“** ist die Kurzform im Kopf (msgctxt „crisis“). „Hilfe“ allein führt nirgends mehr zur Krise.
- **E7 Benennungen:**
  - „Deine Daten“ heißt „Daten herunterladen oder löschen“;
  - „Sitzungen“ heißt „Angemeldete Geräte“;
  - „Sicherheit“ verlässt das Profilmenü.
- **E8 Feedback nur im Kopf** („Fehler melden“, solange Beta). Der Knopf trägt jetzt das Megafon, weil das Sprechblasen-Symbol die Nachrichten zeigen.
- **E9 Jede Seite hat einen Ort.** Neu sind:
  - `settings`: alle Einstellungsseiten samt Themen und Funktionen, Datenquellen, Offline und Assistent;
  - `messages`;
  - `/ill/` gehört zu „Eintragen“;
  - `/recovery/plan/` gehört zum Thema „Genesung“.

  `tests/test_navigation.py` prüft das für alle Adressen; Ausnahmen stehen dort mit Grund.
- **E10 Die Einstellungsleiste kommt aus `nav.py`** (`settings_bar`) und wird in `base.html` gerendert, auch auf den Seiten der App:

  | Gruppe | Einträge |
  |---|---|
  | Persönlich | Profil, Anrede, Benachrichtigungen |
  | kindly einrichten | Themen und Funktionen, Datenquellen, Offline nutzen, Assistent |
  | Praxis (nur Fachkonto) | Praxis und Team, Themen zum Empfehlen |
  | Sicherheit | E-Mail, Passwort, Zwei-Faktor-Anmeldung, Angemeldete Geräte, Sicherheitsprotokoll |
  | Daten herunterladen oder löschen | Herunterladen, Konto löschen |

  Die Ansicht steht als Feld auf der Profilseite und als Schnellschalter im Profilmenü.
- **E11 Keine Adresse ändert sich.** `shared/routes.json` bleibt gleich.

`Place.where` (`row`, `more`, `header`, `settings`) ersetzt `menu: bool`.

## Alternativen

- **Profilmenü als Sammelstelle lassen:** widerspricht der Erwartung aus fast jeder anderen App, dass dort das Konto steht.
- **Einen sechsten Ort in die Zeile:** am Tablet ist kein Platz, und das Handy bliebe anders als der Desktop.

## Konsequenzen

- Neue Orte und Seiten bekommen ihren Platz in `nav.py`. Sonst schlägt `test_every_page_of_a_person_has_a_place` fehl.
- Die Startseite erklärt „Mehr“ statt „Menü rechts“.
- Nicht umgesetzt: getrennte Commits je Arbeitspaket. Die Pakete hängen über `nav.py` und `base.html` eng zusammen, sie sind in einem Commit.
- Ben sollte selbst prüfen (Auftrag Abschnitt 8): ein kurzer Test mit zwei, drei Menschen, die kindly nicht kennen. E5 hat er bestätigt.

## Regulatorik

- Keine Änderung der Zweckbestimmung, kein Medizinprodukt (grün).
- Keine neuen Empfänger von Daten.

## Nachtrag 2026-12-18: Fließendes Raster, Reihenfolge fürs Handy, sichtbares Raster

Ben: Unter dem Widget des Assistenten klaffte eine Lücke, weil sein Inhalt kürzer geworden war. Er will das fließender. Außerdem will er die Reihenfolge auf dem Handy getrennt festlegen und beim Anpassen wieder ein Raster sehen.

- **Fließend statt starr:** Bisher galt „nichts rutscht nach oben“ (2026-12-13), damit Ben bewusst Lücken lassen kann. Jetzt hält jedes Widget den Abstand zu dem, was in seinen Spalten darüber liegt, so wie angeordnet (`layout.flowed`). Eine bewusst gelassene Lücke bleibt. Platz, den ein Inhalt nicht mehr braucht, schließt sich. Ein Widget, das wächst, schiebt die darunter nach unten. Beim Anpassen folgen die gespeicherten Plätze genauso.
- **Reihenfolge auf dem Handy:** Jedes Widget kann einen Platz `m` für das Handy haben, gespeichert in der Anordnung. Die API liefert `phone` und nimmt die Reihenfolge über `PUT /api/v1/home/phone-order` an. Solange die Person nichts festlegt, gilt die Reihenfolge des großen Bildschirms (Zeile, dann Spalte). Ein später hinzugefügtes Widget kommt ans Ende. Festgelegt wird sie in „Seite anpassen“ mit Pfeilen. Auf dem Handy ist diese Liste offen, am großen Bildschirm eingeklappt.
- **Raster beim Anpassen:** Die App zeichnet die Zellen wieder (`.home-cells`). Beim Umzug auf die App waren sie verloren gegangen.
- **Aufgegeben:** Ein ganz freies Raster mit festen Zeilen. Lücken, die Bens Anordnung nicht wollte, schließen sich jetzt von selbst.
- **Fehler in v0.70.0 (behoben in v0.70.1):** Beim Anpassen wanderten Widgets von selbst nach unten. Brauchte ein Inhalt mehr Zeilen, als seine Art erlaubt, speicherte der Server die erlaubte Höhe, die App maß erneut und schob die Widgets darunter bei jeder Runde eine Zeile tiefer. Jetzt bleibt die gespeicherte Höhe in den Grenzen der Art (`layout.storedRows`), und dieselben Höhen werden nie zweimal gespeichert. Neu in „Seite anpassen“: **Lücken schließen** (`layout.compacted`) rückt alle Widgets nach oben, so weit Platz ist.
