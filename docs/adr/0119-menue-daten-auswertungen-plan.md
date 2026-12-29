# ADR-0119: Menü nach Herkunft – Meine Daten, Auswertungen, Plan

- Status: Angenommen
- Datum: 2026-12-08
- Ersetzt teilweise: [ADR-0059](0059-navigation-nach-aufgaben-designsystem.md) (Orte „Meine Werte“ und „Mein Verlauf“, Ben 2026-12-07)

## Kontext

„Mein Verlauf“ mischte eigene Einträge (Tagebuch, Wochenkarte, Fragebögen, Alle Einträge) mit Analysen und mit Zielen und Selbstversuchen. Bei 1024 px passten die sechs Reiter nicht nebeneinander. Analysen werten Werte aus, standen aber nicht bei den Werten. Ben fand den Begriff irritierend. Sein Vorschlag: Alles, was hereinkommt, gehört unter einen Punkt, alles Abgeleitete unter einen anderen.

## Entscheidung

| Menüpunkt | Reiter |
|---|---|
| **Meine Daten** | „Messwerte“ (zweite Reihe: Übersicht, Schlaf, Training, Ernährung, Gewohnheiten, Labor) und „Einträge“ (zweite Reihe: Tagebuch, Wochenkarte, Fragebögen, Alle Einträge) |
| **Auswertungen** | Analysen, Selbstversuche |
| **Plan** | Woche, Aufgaben, Ziele, Erinnerungen |

- Die Planung bleibt ein eigener Punkt (mein Einwand gegen Bens erste Fassung). Wochenplan und Erinnerungen braucht man täglich, Auswertungen selten und in Ruhe.
- **Ziele** sind Vorhaben und kommen unter „Plan“. **Selbstversuche** zeigen, was eine Änderung bewirkt hat, und kommen unter „Auswertungen“ (Ben).
- Die gemeinsame Seite ist dafür geteilt: Ziele bleiben unter `/goals/`, Selbstversuche stehen unter `/goals/experiments/`. Die Links zu fertigen Selbstversuchen auf den Themenseiten zeigen auf die neue Seite.
- **Einfache Ansicht:** Die Analysen bleiben der ausführlichen Ansicht vorbehalten (ADR-0047). Ein Menüpunkt ohne sichtbaren Reiter erscheint nicht, und ein Menüpunkt führt immer auf seinen ersten sichtbaren Reiter. In der einfachen Ansicht führt „Auswertungen“ also zu den Selbstversuchen oder fehlt.
- **Telefon:** In der Leiste unten stehen Heute, Themen, Eintragen, Daten und Mehr.

## Alternativen

- **Bens erste Fassung, Planung bei den Auswertungen:** Dann gingen die täglichen Dinge zwischen den seltenen unter.
- **Analysen bei den Werten:** Damit würde „Meine Daten“ wieder gemischt.

## Konsequenzen

- Adressen und Daten bleiben, es wandern nur Seiten im Menü.
- Die Erklärung „Wo du was findest“ auf der Startseite ist angepasst.

## Regulatorik

Keine Änderung.
