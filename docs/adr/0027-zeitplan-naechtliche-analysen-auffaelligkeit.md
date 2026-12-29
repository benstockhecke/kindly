# ADR-0027: Zeitplan, nächtliche Analysen und einstellbare Auffälligkeit

- Status: Angenommen
- Datum: 2026-12-03

## Kontext

- ADR-0026 hat die täglichen Analysen beim ersten Besuch des Tages angestoßen. Ergebnisse waren so bis zum Besuch vom Vortag, und neue Daten (Schlaf am Morgen, eigene Eingaben) kamen erst am nächsten Tag an.
- Das Abrufintervall der Dienste war nur eine Umgebungsvariable (`KINDLY_SYNC_INTERVAL_MINUTES`). Ben will es in der Verwaltung einstellen.
- Die Grenze für „auffällige“ Trends (0,5 Standardabweichungen) war fest gesetzt. Ben will sie einstellbar haben, mit einer wissenschaftlich begründeten Voreinstellung.

## Entscheidung

1. **Zeitplan in der Verwaltung** (neue Seite „Zeitplan“, Rechte `sources.view_schedule` / `sources.change_schedule`):
   - Abrufintervall für alle Dienste: 15 bis 1440 Minuten. Dazu ein eigenes Intervall je Dienst, das selbst abruft; Datei-Uploads haben keins.
   - Uhrzeit der nächtlichen Analysen (Voreinstellung 05:00).
   - Gespeichert in `schedule_setting` (eine Zeile, keine Personendaten, ohne Row-Level Security wie der Katalog). Der Worker liest sie.
   - Ohne Eintrag gilt weiter die Umgebungsvariable.
   - Ein neues Intervall gilt ab dem nächsten Abruf: Die Verwaltung kann die Zeitpläne der Personen nicht sehen und deshalb auch nicht vorziehen.
2. **Tägliche Analysen über den Worker** (`analysis/schedule.py`):
   - `analysis_schedule` hält je Person nur Pseudonym, Fälligkeit und letzten Lauf.
   - Der Worker darf die Zeiten aller Personen lesen (Policy `worker_schedule`), genau wie beim Abrufplan `sync_state`. Die Analysen selbst legt er im Kontext der jeweiligen Person an.
   - Fällig wird eine Person **jede Nacht** zur eingestellten Stunde und **15 Minuten nach neuen Daten**, egal ob sie aus einem Abruf, einem Upload oder einer eigenen Eingabe kommen. Neue Daten lösen höchstens alle drei Stunden einen Lauf aus.
   - Angestoßen wird das in `map_pending`. Das ist die eine Stelle, durch die alle Daten ins gemeinsame Modell gehen.
   - Der Besuch bleibt Rückfallebene: Gibt es heute noch kein Ergebnis (Worker stand, neue Person), startet die Seite es wie bisher.
   - Ältere Tagesergebnisse löscht der Worker, sobald ein neues fertig ist. Dafür hat er neu INSERT und DELETE auf `analysis_run`, in Row-Level Security.
3. **Auffälligkeit einstellbar** (Tab „Trends“, je Person in `analysis_trend_list.striking_size`):
   - Zur Wahl stehen kleine (0,2 SD), spürbare (0,5 SD, Voreinstellung) und große Veränderung (0,8 SD).
   - Begründung der Voreinstellung:
     - Die kleinste bedeutsame Veränderung (Minimal Important Difference) liegt bei Gesundheitsmessungen über viele Studien nahe einer halben Standardabweichung, im Mittel 0,495 ([Norman, Sloan & Wyrwich 2003](https://doi.org/10.1097/01.MLR.0000062554.74615.4C)).
     - Im persönlichen HRV-Monitoring gilt 0,5 × die eigene Standardabweichung als kleinste lohnende Veränderung ([Plews u. a. 2012](https://doi.org/10.1007/s00421-012-2354-4)).
     - 0,2 und 0,8 sind Cohens übliche Marken für kleine und große Effekte.
   - Die Trendanalyse (Rezept Version 4) behält alles ab 0,2 SD. Die Seiten filtern nach der Wahl der Person, damit eine Änderung sofort wirkt, ohne neu zu rechnen.

## Alternativen

- **Nächtlicher Lauf ohne Tabelle:** Der Worker sucht selbst alle Personen mit Daten. Das hieße, ihm Lesezugriff auf Messwerte über Personen hinweg zu geben. Abgelehnt: Er sieht nur Zeiten, nie Daten (ADR-0006, ADR-0017).
- **Neu rechnen nach jedem Abruf:** Bei stündlichem Abruf mit kleinen Änderungen (Schritte) wären das bis zu 24 Läufe am Tag. Abgelehnt; drei Stunden Abstand reichen für „tagesaktuell“.
- **Auffälligkeit über Signifikanz allein:** Bei vielen Daten ist auch eine winzige Steigung signifikant. Die Größe muss dazukommen.
- **Frei einstellbare Grenze (Schieberegler):** Drei begründete Stufen sind verständlicher und lassen sich belegen.

## Konsequenzen

- Der Worker legt Analysen an und löscht sie. Das ist mehr Recht als bisher, aber immer im Kontext einer Person.
- Die Übertragung von Norman 2003 auf Verläufe einer einzelnen Person ist eine Analogie: Dort ist die Standardabweichung die zwischen Personen, hier die der eigenen Werte über die Zeit. Plews 2012 nutzt dieselbe persönliche Standardabweichung wie kindly.
- Vordefinierte Verwaltungsrollen bekommen die neuen Zeitplan-Rechte nicht von selbst, nur Konten mit allen Rechten. Rollen passt man in der Verwaltung an.
- Eine Stunde gilt für alle Personen. Eine eigene Uhrzeit je Person wäre möglich, ist aber nicht nötig, weil neue Daten ohnehin einen Lauf auslösen.
