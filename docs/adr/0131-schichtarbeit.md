# ADR-0131: Schichtarbeit (Zielgruppe Z9)

- Status: Angenommen
- Datum: 2026-12-09
- Auftrag: [auftrag-zielgruppen-2026-12-08.md](../auftrag-zielgruppen-2026-12-08.md), Z9

## Kontext

Bei Schichtarbeit hängen Schlaf und Befinden an der Schicht. Ohne zu wissen, welcher Tag welche Schicht hatte, sehen Analysen nur Rauschen oder einen scheinbaren Wochentags-Rhythmus.

## Entscheidung

- **Thema `shiftwork`** („Schichtarbeit“) mit dem Baustein „Schichtplan“ (App `shifts`).
- **Schicht je Tag:** früh, spät, nachts oder frei, als eigener Eintrag (`kindly:shift.kind`: 0 frei, 1 früh, 2 spät, 3 nachts). Es gibt drei Wege zum Eintrag:
  - drei Wochen zum Auswählen;
  - ein Rhythmus wie „FFSSNN--“ ab einem Datum für bis zu 17 Wochen;
  - Vorschläge aus den Titeln der verbundenen Kalender („Frühdienst“, „Nachtschicht“, „frei“), die mit dem Speichern übernommen werden.
- **Schlaf und Tageslicht je Schichtart:**
  - Mittel des Schlafs danach (die Nacht, die am Folgetag endet) und des Sonnenscheins am Wohnort an solchen Tagen, über vier Monate.
  - Das Wetter dient nur als Hinweis auf das Tageslicht (Stand 120).
- **Analyse:**
  - Die Schicht ist eine Kategorie, kein Messwert (`analysis.features.CATEGORIES`). Sie geht nicht in die Suche nach Zusammenhängen und bekommt keine eigenen Muster.
  - Sie wird aber ein neues **Zeitmuster** neben Wochentag, Jahreszeit und Zyklus (`analysis/timing.py`): Ein Wert unterscheidet sich je Schichtart (Kruskal-Wallis, p < 0,001, mindestens 8 Tage je Schichtart, mindestens eine halbe Standardabweichung).
  - Nachtwerte werden mit der Schicht des Vortags verglichen.
  - Text: „Schlafdauer ist nach Schichten ‚früh‘ am höchsten … nach Schichten ‚nachts‘ am niedrigsten …“

## Alternativen

- **Die Schicht als Messwert in alle Analysen:** verworfen. 0 bis 3 ist keine Größe; Korrelationen damit wären sinnlos.
- **Nur aus dem Kalender lesen:** verworfen. Viele haben ihren Schichtplan nicht im Kalender. Der Kalender bleibt ein Vorschlag.

## Konsequenzen

- Mit eingetragenen Schichten können Wochentags-Muster zurückgehen, wenn der Rhythmus nicht an Wochen gebunden ist. Das ist gewollt.

## Regulatorik

- **Zweckbestimmung:** passt: Kontext sammeln, Werte je Schicht beschreiben.
- **Medizinprodukt:** grün. Es gibt keine Bewertung und keine Empfehlung zu Schichtmodellen.
- **Neue Empfänger:** keine. Der Schichtplan liegt im Bereich „Stress und Erholung“ wie Kalender und Aufgaben.
- **DSFA:** keine Änderung.
