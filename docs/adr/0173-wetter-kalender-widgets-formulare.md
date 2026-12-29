# ADR-0173: Wetter- und Kalender-Widget; Formulare behalten Eingaben und zeigen das falsche Feld

- Status: Angenommen (von Claude entschieden, an Ben delegiert)
- Datum: 2026-12-13
- Anlass: Ben am 2026-12-13:
  - „Außerdem möchte ich ein konfigurierbares Wetter-Widget und ein konfigurierbares Kalender-Widget haben.“
  - „Bei einem Eintragungsfehler werden die bereits eingegebenen Werte gelöscht … Bei einem Fehler soll er mir auch zeigen, in welchem Feld dieser liegt.“
  - „Das sollte in allen Bereichen so sein, wenn ich manuell etwas ausfüllen muss.“

## Entscheidung

1. **Wetter-Widget** (`weather`):
   - Die Quelle „Wetter und Tageslicht“ (Open-Meteo, ADR-0094) holt zusätzlich eine Vorhersage für 7 Tage, als eigene Datenart `forecast`. Je Tag gibt es einen Rohdatensatz, der bei jedem Abruf erneuert wird.
   - Eine Vorhersage ist keine Messung. Sie wird deshalb nicht in Werte übersetzt und zählt in keiner Auswertung.
   - Bestehende Wetterverbindungen bekommen die Datenart per Migration (`sources/0023`).
   - Einstellbar sind 1, 3 oder 7 Tage. Außer Himmel und Temperatur lassen sich Regen (Menge und Wahrscheinlichkeit), Wind, UV sowie Sonnenschein mit Sonnenauf- und -untergang zuschalten.
   - Ohne Wetterquelle zeigt das Widget den Weg zum Verbinden.
   - Der Himmel kommt aus dem WMO-Wettercode, in Worten und mit einem Lucide-Symbol. Die Symbole für Wolken, Regen, Schnee, Gewitter und Nebel sind neu in der Symboldatei.
2. **Kalender-Widget** (`calendar`):
   - Es zeigt die nächsten 1, 2, 3 oder 7 Tage: eigene Einträge in kindly und die Termine der verbundenen Kalender, wie im Wochenplan (ADR-0090).
   - Jeder verbundene Kalender und die eigenen Einträge lassen sich einzeln ausblenden. Gespeichert wird, was ausgeblendet ist, damit ein neu verbundener Kalender von selbst erscheint.
   - Vergangene Termine von heute erscheinen blasser.
3. **Formulare:**
   - Eine Ablehnung des Servers kann ihr Feld nennen (`core/said.refuse`, `Said.field`).
   - In der App bleiben bei einer Ablehnung alle Eingaben stehen. Neu beginnt ein Formular nur nach erfolgreichem Speichern. Das abgelehnte Feld wird markiert (`aria-invalid`), der Grund steht darunter, und der Cursor springt hin (`ui/Refused.tsx`).
   - Auf den Seiten, die noch der Server baut, hielt `keep.js` die Eingaben schon (ADR-0086). Jetzt markiert es dort ebenso das genannte Feld.
   - Eine Prüfung aller Formulare fand Fehler bei der Übernahme von Laborwerten aus Dokumenten sowie beim Schichtplan, bei der Frauengesundheit, beim Planen von Aktivitäten, bei eigenen Fertigkeiten und bei Nebenwirkungen. Alle sind behoben.
   - Ihr Feld nennen bisher die Medikamente (Name, Einnahmezeiten, Ende) und das Datum der Blutprobe. Die übrigen Ablehnungen folgen Schritt für Schritt.

## Alternativen

- **Vorhersage direkt aus der Web-Anwendung abrufen:** Die Web-Anwendung darf nicht ins Internet, nur der Worker (ADR-0094). Verworfen.
- **Kalender-Widget als Teil von „Heute“:** „Heute“ zeigt Erinnerungen und Fälliges des Tages. Ein eigenes Widget ist für mehrere Tage und für die Wahl der Kalender klarer.
- **Jedes Formular einzeln reparieren:** Ohne gemeinsame Ablehnung mit Feld müsste jedes Formular Texte deuten. Verworfen.

## Regulatorik

- Keine neue Zweckbestimmung, kein Medizinprodukt (grün).
- Keine neuen Empfänger. Open-Meteo bekommt wie bisher nur die gerundeten Koordinaten.

## Nachtrag (v0.48.0, Ben am 2026-12-13)

- **Empfehlungen** (ADR-0172):
  - Je Widget ein Zeitraum (heute, diese Woche oder allgemein), gewählt in seinen Einstellungen; für einen weiteren ein weiteres Widget. Der Titel nennt den Zeitraum.
  - Jede Empfehlung hat eine Kernaussage von höchstens sechs Wörtern (fett) und darunter die Begründung („auf den ersten Blick erkennbar“). Ältere Analysen ohne Kernaussage erscheinen als Text.
- **Kalender als Zeitachse** (Einstellung „Ansicht“), nach Bens Bild aus Outlook:
  - Je Tag eine Spalte, Termine als Blöcke zu ihrer Zeit, überlappende nebeneinander, ganztägige oben, eine Linie bei „jetzt“.
  - Gezeigt werden 7 bis 21 Uhr, weiter, wenn Termine außerhalb liegen.
  - Jeder Kalender hat eine eigene Farbe (bei Outlook über Graph je Kalender dort), Einträge aus kindly die Farbe der Seite.
- **Welche Outlook-Kalender:**
  - In den Einstellungen der Outlook-Verbindung (Microsoft-Konto) gibt es „Diese Kalender lesen“: ein Mehrfach-Auswahlfeld (neue Feldart `multi` in `write_settings`) mit allen Kalendern dort, auch geteilten und nur lesbaren. Die Liste holt der Worker bei jedem Abgleich (`options["readable"]`).
  - Ohne Haken wird wie bisher der Hauptkalender und der Kalender gelesen, in den kindly schreibt.
  - Abgewählte Kalender verschwinden sofort aus Wochenplan, Widget und Assistent, nicht erst nach den nächsten Abrufen.

## Nachtrag (v0.51.0, Ben am 2026-12-13)

- **Lücken im Raster** („im Raster freier verteilen, sodass ich bewusst Lücken lassen kann“):
  - Widgets rutschen nicht mehr nach oben. Weder beim Speichern noch beim Entfernen schließt der Server oder die App Lücken.
  - Überlappen zwei Widgets, weicht nur das andere nach unten aus.
  - Ausnahme: Leere Zeilen über allen Widgets entfernt der Server, etwa nach dem Wegfall eines veralteten Widgets ganz oben. Eine leere Fläche am Seitenanfang ist nie gewollt.
  - „Nach unten“ rückt ein Widget eine Zeile tiefer, statt über das nächste zu springen.
  - Ein Widget, dessen Inhalt mehr Platz braucht als angeordnet, schiebt die darunter weiterhin nach unten.
- **„Mit deinen Datenquellen“ auf der Themen-Seite** (Glukose erschien auch ohne passende Quelle):
  - Ein Thema zählt dort nur, wenn eine verbundene Quelle die Daten liefert, um die es geht (`Module.fed_by`), nicht schon die, die es daneben zeigt.
  - Glukoseverlauf braucht Glukose, Getränke und Rauchfrei brauchen Konsum.
  - Kopfschmerz-Tagebuch und Schichtplan zählen nie, denn sie leben von den Einträgen der Person.
- **Chat-Widget:** Antworten erscheinen formatiert wie im Chat-Fenster, mit Absätzen, Aufzählungen und Fettdruck (`ChatText.tsx`), als Elemente, nie als HTML.
- **Fokusrahmen:** Der Inhaltsbereich jedes Widgets hat 5 Pixel Luft, damit der Rahmen eines Felds am Rand nicht abgeschnitten wird.
- **Widget des Assistenten als Baukasten** (ADR-0176, Ben: „auch Werte abzufragen (quasi wie die Schnelleingabe). Allgemein soll er alle Möglichkeiten haben und auch Dinge kombinieren können“):
  - Bausteine sind Karte, Text, bis zu drei Rückfragen, Felder zum Eintragen wie der Schnelleintrag, ein Wert mit Kurve und ein Link zu einer Seite von kindly. Höchstens acht Bausteine in beliebiger Folge, wahlweise mit Ablaufzeit.
  - Mit `get_board` liest der Assistent den aktuellen Inhalt und die Antworten darauf.
  - Werte und Eingabefelder nur aus den Bereichen, die die Person dem Assistenten erlaubt hat.

## Nachtrag 2026-12-18: Jeder Kalender einzeln, in eigener Farbe

Ben: Im Kalender-Widget will er einstellen, welche Kalender erscheinen und in welcher Farbe.

- **Auswahl pro Kalender:** Die Einstellung zeigt jeden gelesenen Kalender einzeln (`planner.external.calendar_choices`), bei Outlook also z. B. „Privat“, „Vorlage“ und „Familie“, statt nur der Verbindung. Gespeichert wird in `skip` der Schlüssel des Kalenders (`calendar_key`). Eine früher abgewählte ganze Verbindung bleibt abgewählt. Neue Kalender erscheinen.
- **Farbe pro Kalender:** `colours` ordnet einem Kalender (und `own` für kindlys Einträge) eine von neun Farben zu (`own`, `c0` bis `c7`). Ohne Wahl bekommt jeder Kalender wie bisher eine feste eigene Farbe. Die Listenansicht markiert jetzt jeden Eintrag mit einem Farbstrich.
