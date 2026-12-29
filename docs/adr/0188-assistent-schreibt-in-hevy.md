# ADR-0188: Der Assistent schreibt in Hevy

- Status: Angenommen
- Datum: 2026-12-16

## Kontext

Ben, 2026-12-16: „Außerdem möchte ich, dass der Assistent auch in Hevy schreiben kann.“

Bisher schrieb kindly nur an einer Stelle in Hevy: Ein Trainingsplan aus dem Behandlungsplan wird auf Knopfdruck zu einer Routine (ADR-0056). Die Übungen wurden dabei erst im Worker über ihren Namen zugeordnet; Übungen ohne Treffer fielen weg. Hevys Schnittstelle (developers.hevy.com/openapi.json, Stand 2026-12-16) kann Routinen anlegen (`POST /v1/routines`) und ersetzen (`PUT /v1/routines/{id}`) sowie Trainings eintragen (`POST /v1/workouts`).

## Entscheidung

1. **Vier Werkzeuge**, nur mit dem Bereich Training und verbundenem Hevy:
   - `find_hevy_exercises`: Übungen der Person suchen (Hevys Liste und eigene), mit genauem Namen und Art.
   - `get_hevy_routines`: die Routinen, wie zuletzt abgeglichen, mit `routine_id`.
   - `propose_hevy_routine`: neue Routine oder, mit `routine_id`, eine geänderte. Die Änderung ersetzt die Übungen als Ganzes, wie Hevys PUT.
   - `propose_hevy_workout`: ein erledigtes Training eintragen.
2. **Immer nur als Angebot.** Wie bei Aufgaben, Gewohnheiten und Terminen bestätigt oder bricht die Person im Chat ab. Unter dem Vorschlag steht jede Übung mit ihren Sätzen, damit klar ist, was geschrieben wird.
3. **kindly prüft im Code** (`sources/hevy_out.py`), beim Vorschlag und noch einmal beim Bestätigen:
   - Übungen nur mit ihrem genauen Namen aus den eigenen Vorlagen, nie geraten.
   - Jeder Satz passt zur Art der Übung (z. B. Wiederholungen bei Gewicht × Wiederholungen, Dauer beim Plank, kein Gewicht, wo es keins gibt); Zahlen in plausiblen Grenzen; RPE nur mit Hevys Stufen.
   - Eine geänderte Routine muss es geben; sie bleibt in ihrem Ordner, und Notizen einer behaltenen Übung bleiben.
   - Ein Training liegt in der Vergangenheit, dauert höchstens 12 Stunden und ist höchstens 60 Tage her. Ortszeit wird nach UTC umgerechnet.
4. **Trainings sind standardmäßig privat** (`is_private`), damit nichts ungefragt bei Followern in Hevy erscheint. Öffentlich nur, wenn die Person es sagt.
5. **Geschrieben wird im Worker**, der den Schlüssel hält (Auftrag `hevy_write`). Lehnt Hevy ab, steht im Auftrag nur die Art des Fehlers (z. B. „HTTP 400“), nie Hevys Antworttext.

## Was wir dafür aufgeben

- Eine Änderung ersetzt die Routine, wie sie zuletzt abgeglichen wurde. Hat die Person sie in Hevy seitdem geändert, gehen diese Änderungen verloren. Der Abgleich der Routinen läuft regelmäßig; der Vorschlag zeigt die ganze neue Fassung.
- Ob Hevy den Auftrag angenommen hat, zeigt der Chat nicht sofort; der Knopf sagt „An Hevy übergeben“. Das Ergebnis erscheint mit dem nächsten Abgleich in Hevy und in kindly.
- Supersätze, Ordner anlegen und Körpermaße schreiben bleiben vorerst draußen.
