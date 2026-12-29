# Frauengesundheit (`features/women`)

Zwei Seiten in zwei Rahmen (ADR-0053, ADR-0062, ADR-0067): „Zyklus und Schwangerschaft“ `/women/` (Inhalt folgt der Lebensphase) und „Wechseljahre“ `/women/menopause/` (`?tab=insight|body`). Beide mit `?d=<Tag>` (Eintrag des Tages) und `?m=2026-11` (Kalender).

- `api.ts`: `GET /api/v1/women?page=cycle|menopause&d=&m=&tab=`, `PUT /women/settings`, `PUT /women/day`, `POST /women/strength`, `POST /women/calendar`; die monatliche Erinnerung an einen Fragebogen ist der Endpunkt der Fragebögen (Server: `src/women/api.py`; Logik: `src/women/views.py`; Regeln: `cycle.py`, `pregnancy.py`, `menopause.py`).
- `WomenPage.tsx`: Seite. `DayForm.tsx`: Eintrag des Tages. `MonthCalendar.tsx`: Kalender der Blutungen. `Menopause.tsx`: die Reiter „Auswertung“ und „Herz und Stimmung“.

## Regeln

- **Der Zyklus ist eine Schätzung aus den Einträgen:** „keine Verhütungsmethode und keine Aussage über fruchtbare Tage“ steht immer dabei. Alle Sätze zu Zyklus, Schwangerschaft und Vergleichen kommen fertig vom Server.
- **Was zusammenkam, ist keine Ursache:** Der Satz dazu steht beim Vergleich der Tage mit und ohne möglichen Auslöser.
- **Eigene Werte ohne Bewertung** (Blutdruck, Cholesterin); der Vorschlag für den Wochenplan ist nie eine Pflicht.
- **Der Kalender sagt den Zustand jedes Tages in Worten**, nicht nur durch Farbe (ADR-0086).
- Welche Phasen und welche Seite eine Person hat, entscheidet der Server (Module); Phase und Daten sind verschlüsselt und kommen nie in den Speicher des Browsers.

## Prüfen

```
cd frontend && npx vitest run src/features/women
```
