# ADR-0157: Fachansichten je Rolle

- Status: Angenommen
- Datum: 2026-12-11
- Ergänzt: ADR-0035 (Ansicht je Fachrolle), ADR-0036 (Schwerpunkt), ADR-0153 (Angehörigenkonto)
- Auftrag: [docs/auftrag-fachrollen-ui-2026-12-10.md](../auftrag-fachrollen-ui-2026-12-10.md), Review am Stand `327a30c`

## Kontext

Das Review der Fachansichten hat geprüft, was die zwölf Berufe, das Angehörigenkonto und ein leeres Fachkonto sehen. Ergebnis:

- **Gleiche Startseite für alle:** Alle 13 Konten bekamen dieselbe Startseite mit denselben vier Widgets (FUI-01).
- **Nur die Werte waren rollenspezifisch:** Die Rolle wechselte nur, welche Werte als Karten oben stehen und welche fünf Spalten die Übersicht hat.
- **Die Übersicht trug nicht:**
  - 32 % leere Zellen bei der Ärztin;
  - waagrechtes Scrollen bei 11 von 13 Konten;
  - am Handy war nur eine Wertspalte sichtbar (FUI-02).
- **Werte ohne Rücksicht auf ihre Art:** Ein Ja/Nein-Wert erschien als gerundetes 7-Tage-Mittel: „Konsum am Tag: 0“ in einer Woche mit drei Konsumtagen (FUI-03).
- **Drei Vokabulare für Rollen:** Es gab 12 Berufe, 5 Beziehungen beim Teilen und 14 Sichten. Eine Schwangere konnte nicht mit „Hebamme“ teilen (FUI-05).

Ben hat die Entscheidungen E1 bis E8 an die Review-Sitzung delegiert: „Grundsätzlich eine Übersichtsseite mit Widgets, der Rest wird auf die Bedürfnisse der jeweiligen Rolle zugeschnitten.“ Diese ADR hält sie fest. E9 (zweiter Faktor) steht in ADR-0158.

## Entscheidung

**Gemeinsamer Rahmen, Rollenpaket je Rolle.**

- **Rahmen:** Navigation, Startseite als Widget-Raster, Personenliste, Personenansicht mit Reitern und Nachrichten sind für alle gleich.
- **Reihenfolge auf jeder Startseite:** erst Neues und Offenes, dann der Blick der Rolle, dann Einzelheiten zu einer Person (Shneiderman 1996; Endsley 1995).

**E1: Ein Register der Rollen** (`sharing/roles.py`).
- Je Beruf, für Angehörige und für Nahestehende legt ein `RoleView` fest:
  - Schwerpunkt;
  - Übersichtsspalten;
  - Standard-Widgets (Zeilen aus Art und Breite);
  - Abschnitte der Personenansicht;
  - Beziehung beim Teilen;
  - `clinical`: übliche Bereiche und Pfeile ja oder nein.
- `sharing/profiles.py` ist nur noch eine dünne Schicht darüber.
- `sharing/domains.py` bezieht Beziehungen und Rollenmengen aus dem Register.
- Das Register gehört zum Release, wie die vordefinierten Verwaltungsrollen (ADR-0150).

**E2: Beziehungen beim Teilen sind die Berufe.**
- Neu sind `physiotherapist`, `occupational`, `addiction`, `midwife`, `diabetes`, `peer` und `other`, je mit vorgeschlagenen Bereichen.
- `therapist` bleibt als Schlüssel und heißt jetzt Psychotherapie.
- Das Formular zeigt zwei Gruppen: „Medizin und Therapie“, „Beratung und Begleitung“.
- Migration `sharing/0028` ändert nur die Auswahlwerte, keine Daten.
- Der Kopf der Personenansicht nennt die Beziehung nur, wenn sie vom eigenen Beruf abweicht.

**E3: Eine Spalte erscheint nur, wenn mindestens ein Drittel der Personen den Wert hat.**
- Höchstens fünf Spalten.
- „Daten bis“ steht direkt nach dem Namen.
- Die Köpfe sind kurz: „Blutdruck“, „Ruhepuls“. Der volle Name steht im `title` und in der Legende.

**E4: Darstellung nach Art des Werts.**
- `health/value_kinds.py` ordnet jedem Begriff eine Art zu: Messwert, Ja/Nein, Stufe, Menge je Tag, Paar, Labor oder Gewicht. Das geschieht über den Code und über einfache Regeln, etwa „0–1 ohne Nachkommastellen ist Ja/Nein“.
- `sharing/kinds.py` rechnet jede Art auf ihre Weise:

  | Art | Darstellung |
  |---|---|
  | Ja/Nein | „3 von 7“, dazu 28 Tage |
  | Stufe | höchster Wert der 7 Tage |
  | Menge | Summe gegen das Wochenmittel der vier Wochen davor |
  | Paar | Blutdruck „127/84“ in einer Karte und einer Spalte |
  | Labor | letzter Befund, nie „veraltet“ |
  | Gewicht | letzter Wert und Änderung über 30 Tage |

- **Ab wann ein Wert als veraltet gilt, hängt von der Art ab:**
  - Messwert: nach 7 Tagen;
  - Gewicht: nach 14 Tagen;
  - Ja/Nein: nach 3 Tagen;
  - Labor: nie.
- Übersicht, Schwerpunkt, Widgets und Gastansicht rechnen alle so.

**E5: Navigation „Übersicht · Personen · Nachrichten“.**
- Am Handy erscheint sie als Tab-Leiste unten.
- Auf jeder Seite ist genau ein Eintrag mit `aria-current` markiert; die Personenansicht gehört zu „Personen“.
- „Themen“ steht nur noch im Profilmenü und im Reiter „Plan und Vorschläge“.
- Angehörige sehen „Übersicht · Name der Person“ (oder „Menschen, die ich pflege“).
- `/care/` ist die eine Liste der Personen:
  - Spalten der Rolle;
  - Suche nach Namen;
  - Sortierung nach Name, Datenstand oder letztem Blick;
  - Filter: neu, ohne neue Werte, endet bald, ungelesene Nachrichten.

**E6: Übersicht am Handy als Karten, ab Tablet als Tabelle ohne waagrechtes Scrollen.**

**E7: Personen werden nie nach ihren Werten geordnet.**
- Sortiert wird nur nach Name, Datenstand und letztem Blick.
- Wer außerhalb des üblichen Bereichs liegt, steht weiter nur hinter dem medizinischen Teil `pro_alerts`.
- Die neuen Widgets fassen zusammen, sie werten nicht.

**E8: Genesungsbegleitung und Angehörige ohne übliche Bereiche und ohne Pfeile** (`clinical = False`).

**Neue Widgets:**
- `since` (Seit Ihrem letzten Blick)
- `messages`
- `quiet` (Ohne neue Werte)
- `diary_week` (die letzten sieben Tage)
- `use_week` (Konsum und Drang)
- `glucose` (nur mit `KINDLY_GLUCOSE` und dem Teil `glucose`; Zeit im Zielbereich nur im eigenen Bereich der Person)
- `bp_week`
- `training_week`
- `tasks`
- `care_today` (Medikamente heute, letzter Blutdruck, Getrunkenes, „Für … handeln“)

**Standard-Startseiten:**
- Jede Rolle hat ihre eigene, wie in Abschnitt 5 des Auftrags.
- Eine gespeicherte Startseite, die genau dem alten Standard entspricht, gilt als nicht angepasst und bekommt den neuen. Wer selbst angeordnet hat, behält seine Seite.
- Ein Fachkonto ohne Freigaben sieht statt vier leerer Widgets drei Schritte.

**Personenansicht:**
- **Reihenfolge:** Die Abschnitte des Reiters „Übersicht“ folgen dem Register.
- **Neue Abschnitte:**
  - Konsumkalender über vier Wochen;
  - Glukose über 14 Tage;
  - Trainingswoche;
  - Blutdruck als Punkte der letzten 14 Tage, ohne Grenzlinien.
- **Nachrichten:**
  - „Seit Ihrem letzten Blick“ hat einen Knopf „Nachricht schreiben“, wo Nachrichten möglich sind.
  - Bei ungelesenen Nachrichten steht dort der letzte Satz.
- **Übliche Bereiche** stehen nur noch in den Karten.
- **Schwerpunkt-Menü:** „Schwerpunkt zusammenstellen“ und „Weitere Werte anfragen“ sind ein Menü.
- **Ende der Seite:** „Nicht mehr empfangen“ steht in einem eigenen Abschnitt „Freigabe“ am Ende, mit Bestätigung.
- **Physiotherapie:** Der Schwerpunkt lässt sich wahlweise „seit Beginn der Freigabe“ zeigen.
- **Gastansicht:** Sie bekommt dieselben Reiter.

**Schwerpunkt-Editor:**
- Er zeigt eine Liste der gewählten Werte mit „hoch“, „runter“ und „entfernen“ und eine einzige Auswahlliste zum Hinzufügen; ein Suchfeld filtert sie.
- Die Vorschläge der Rolle stehen als Knöpfe da.
- Werte, die einen neuen Bereich öffnen, sind schon vor dem Senden markiert.
- Der Editor geht auch ohne JavaScript.

**Ladezeit:**
- Je Person werden nur die Codes der Spalten und Widgets der Rolle gelesen: Werte mit üblichem Bereich über 90 Tage, alle anderen über 40.
- Das Ergebnis bleibt je Freigabe zehn Minuten im **Prozessspeicher**. Der Schlüssel besteht aus der Freigabe, ihren Einstellungen, Tag, Sprache und dem Stand der Werte der Person (letzter Tag, neueste Zeile, Anzahl).
- „Seit dem letzten Blick“ wird im selben Lesekontext gezählt.
- Die Nachrichtenliste braucht zwei Abfragen statt zwei je Freigabe.

## Alternativen

- **Sichten, Beziehungen und Widgets getrennt lassen:** So waren FUI-05 und FUI-08 entstanden.
- **Rollen in der Datenbank konfigurieren:** Das ist flexibler, braucht aber eine Verwaltungsseite und Tests für jede Kombination.
- **Frei wählbare Spalten als Standard:** Die meisten Menschen passen Software nicht an (Mackay 1991). Der Standard muss also stimmen. Freie Spalten können als Einstellung des Widgets dazukommen.
- **Selbständig umsortierende Startseiten:** Sie sind langsamer als feste (Findlater & McGrenere 2004). Deshalb gibt es feste Standards je Rolle und das Anpassen bleibt.
- **Den Cache in die Cache-Tabelle legen:**
  - Die Tabelle liegt in der Kontendatenbank. Dort hätten gerechnete Gesundheitswerte neben den Konten gelegen, an der Zeilensicherheit vorbei (ADR-0008).
  - Der Prozessspeicher kostet einen Neuaufbau je Prozess, hält aber die Trennung.

## Begründung

- **Rollen:** Fachleute wechseln zwischen Personen, nicht zwischen Rollen. Der Rahmen bleibt gleich, nur die Standards und die Darstellung folgen der Rolle.
- **Art des Werts:** Sie gehört zum Begriff, damit jede Seite gleich rechnet. Ohne Feld in `Concept` reicht ein Verzeichnis, eine Migration des Datenmodells ist nicht nötig.
- **Medizinprodukt-Grenze:**
  - Zusammenfassen und Zählen dessen, was die Person eingetragen hat, ist erlaubt, ebenso der Datenstand.
  - Ordnen nach Werten und Markieren bleibt hinter `pro_alerts`.

## Konsequenzen

- **Neue Rolle:** Sie braucht nur einen Eintrag in `REGISTER` und, wenn nötig, eine Beziehung in `RELATIONS`. `tests/test_pro_roles.py` prüft, dass jeder Beruf genau einen Eintrag mit Schwerpunkt und Widgets hat.
- **Bestehende Startseiten:** Sie wechseln nur, wenn sie genau dem alten Standard entsprechen.
- **Prozessspeicher:**
  - Zwischen zwei Abrufen kann eine Änderung bis zu zehn Minuten unsichtbar bleiben, wenn sie keine Observation ändert.
  - „Heute bei …“ wird deshalb nie zwischengespeichert, weil sich Einnahmen ohne neuen Messwert ändern.
- **Offen** (Auftrag, Abschnitt 9):
  - ein Durchgang mit echten Fachleuten;
  - die Frage zu Glukose an den Anwalt, auch für die Diabetesberatung;
  - die Übergabe-Notiz im Team als eigenes Thema.
- **Browser-Prüfungen in `ci/design/check.py`:**
  - kein waagrechter Überlauf bei 1440 und 1024 px;
  - am Handy Karten statt Tabelle und drei Menüeinträge;
  - die erste Schwerpunkt-Karte am Handy oberhalb von 600 px.

## Regulatorik

- **Zweckbestimmung:** Sie passt. Die neuen Widgets zählen und fassen zusammen. Es gibt keine Schwellen, keine Warnungen und keine Rangfolge nach Werten (E7). Glukose bleibt hinter `KINDLY_GLUCOSE` und dem Teil `glucose`.
- **MDR:** grün für die Zusammenfassungen, gelb wie bisher für `pro_alerts` (ADR-0106, ADR-0145).
- **Empfänger:** keine neuen Empfänger, kein Drittland.
- **Freigaben:** Was eine Fachperson sieht, entscheidet weiter allein die Freigabe. Jede Person wird in ihrem eigenen Lesekontext gelesen.
- **DSFA:** keine Änderung. Neu ist ein Cache im Prozessspeicher. Er ist flüchtig, bleibt im Webprozess und hält höchstens 2000 Einträge zehn Minuten.
