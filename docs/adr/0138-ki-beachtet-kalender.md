# ADR-0138: Die KI beachtet Kalender und Sport-Blocker bei Vorschlägen

- Status: Angenommen
- Datum: 2026-12-09
- Anlass: Ben am 2026-12-09: „für Aufgaben und Termine (Trainings) soll die KI, falls verbunden, auch Kalender (und mögliche z.B. für Sport) Blocker berücksichtigen.“

## Entscheidung

- **`planner/slots.py`** rechnet freie Zeiten zwischen 7 und 21 Uhr.
  - **Belegt sind:**
    - Termine der verbundenen Kalender (Google, Outlook), sofern sie als „beschäftigt“ markiert sind; „frei“ markierte Termine und ganztägige Termine ohne Abwesenheit blockieren nicht;
    - ganze Tage, die als „abwesend“ markiert sind;
    - kindlys eigene Einträge mit Uhrzeit, wöchentliche an ihrem Wochentag; ohne Ende zählen 30 Minuten.
  - **Sport-Blocker** sind Kalendertermine und eigene Aktivitäten, deren Titel nach Sport klingt: Training, Laufen, Gym, Yoga, Physio und weitere, auch in Zusammensetzungen wie „Lauftraining“ oder „Wassersport“, nicht aber „Transport“. Für ein Training sind sie die erste Wahl, für alles andere sind sie belegt.
  - Heraus kommen nur Zeiten, nie Titel.
- **Neue Werkzeuge des Assistenten** im Bereich „Termine“:
  - `find_free_times` liefert die freien Fenster und, bei Trainings, die Sport-Blocker.
  - `propose_appointment` schlägt einen Eintrag in kindlys Kalender vor. kindly prüft die Zeit, und eine Überschneidung wird mit Begründung abgelehnt.
  - Die Person bestätigt den Vorschlag mit einem Knopf. Beim Bestätigen prüft kindly die Zeit noch einmal. Der Eintrag ist eine Aktivität (bei Trainings) oder „Sonstiges“, Herkunft „Assistent“.
- **Fälligkeit von Aufgaben:** Der Assistent soll dafür einen Tag wählen, der nicht schon voll ist (`get_calendar`). Das steht in der Anweisung an den Assistenten.

## Was wir dafür aufgeben

- In Google oder Outlook schreibt kindly nichts. Dafür bräuchte es Schreibrechte auf den Kalender. Der Vorschlag landet in kindlys eigenem Kalender, der die externen Termine daneben zeigt.
- Ob ein Termin Sport ist, erkennt kindly an Wörtern im Titel. Ein Blocker „Zeit für mich“ zählt deshalb nicht als Sport.
