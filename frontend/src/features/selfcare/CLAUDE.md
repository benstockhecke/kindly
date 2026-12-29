# Selbstfürsorge (`features/selfcare`)

Vier Seiten in vier Rahmen (ADR-0068): Vorsorge `/selfcare/checkups/`, Blutdruck `/selfcare/blood-pressure/`, Männergesundheit `/selfcare/men/` (`?d=<Tag>`), Schlaftagebuch `/selfcare/sleep-diary/` (`?d=<Tag>`).

- `api.ts`: `/api/v1/selfcare/checkups` (+ `birth-year`, `{key}/{done|calendar}`), `/pressure`, `/men`, `/sleep` (Server: `src/selfcare/api.py`; Logik: `src/selfcare/views.py`; Regeln: `checkups.py`, `pressure.py`, `days.py`).
- `CheckupsPage.tsx`, `PressurePage.tsx`, `MenPage.tsx`, `SleepPage.tsx`, `parts.tsx` (gemeinsame Teile).

## Regeln

- **kindly beurteilt weder Gesundheit noch Werte.** Was als erhöht gilt (135/85) oder empfohlen wird (85 % Schlafeffizienz), steht als Aussage der Leitlinien bzw. Ratgeber da, mit dem Rat, mit der Ärztin zu sprechen. Keine Farben für „gut“ oder „schlecht“.
- Wann eine Vorsorge fällig ist, der Mittelwert der Messwoche (ohne den ersten Tag) und die Sätze zu den letzten Wochen kommen fertig vom Server.
- **Lust und Erektion** gibt es nur mit dem Modul „Sexualität“ und sind nur für die Person; die Seite sagt das.
- **Schätzungen reichen** beim Schlaftagebuch: Der Satz „nachts nicht auf die Uhr schauen“ bleibt.

## Prüfen

```
cd frontend && npx vitest run src/features/selfcare
```
