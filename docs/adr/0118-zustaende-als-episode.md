# ADR-0118: Zustände als Episode

- Status: Angenommen (Entscheidung ohne Umbau)
- Datum: 2026-12-08
- Auftrag: [auftrag-datenarchitektur-2026-12-08.md](../auftrag-datenarchitektur-2026-12-08.md), AP 6.2 (DA-30, KON-02)

## Kontext

Neben dem gemeinsamen Modell (ADR-0015) halten drei Apps zeitliche Zustände:
- **Behandlungsplan:** die Erledigt-Tage einer Aufgabe (`careplan_task.done_days`, eine JSON-Liste).
- **Lebensphase:** Schwangerschaft und Geburt (`women_settings.box`).
- **Selbstversuch:** eine Intervention mit Zeitraum (`goals.experiment`).

Im Modell wären sie für Analyse, Freigabe nach Konzept und Zeitleiste nutzbar. Die Analyse kann heute zum Beispiel nicht „während der Schwangerschaft“ filtern.

## Entscheidung

1. **Regel:** Ein Zustand mit Zeitraum, der für Auswertungen zählt, gehört als `Episode` ins gemeinsame Modell, ein Ereignis je Tag als `Observation`. Beides entsteht über einen Rohdatensatz und einen Mapper, wie die übrigen eigenen Einträge.
2. **Heute kein Umbau.** Die drei Fälle bleiben, wie sie sind. Wenn eine Auswertung sie braucht, kommen sie so ins Modell:
   - Lebensphase als Episode `kindly:phase.pregnancy`;
   - Selbstversuch als Episode `kindly:experiment` (der Titel bleibt verschlüsselt in `goals`);
   - Erledigt-Tage als Observation 0/1 je Tag.
3. **Pflicht für neue Apps mit Zeitbezug:** Sie begründen in ihrer ADR, warum ein Zustand nicht ins Modell geht. Vorlage ist die Medikation (ADR-0117): Der Zustand bleibt eine eigene Tabelle, die Ereignisse gehen ins Modell.

## Alternativen

- **Sofort alles umbauen:** Das kostet ohne aktuellen Nutzen. Die Medikation war der dringende Fall (ADR-0117).
- **Keine Regel:** Jede neue App baute ihr eigenes Silo mit eigener Freigabe, eigenem Export und eigenem Assistenten-Zugriff (KON-01).

## Konsequenzen

- Bis zum Umbau rechnet die Analyse ohne Lebensphase und Erledigt-Tage.
- `done_days` wächst weiter in einer Zeile; gesperrt wird beim Ändern (ADR-0112).

## Regulatorik

Keine Änderung.
