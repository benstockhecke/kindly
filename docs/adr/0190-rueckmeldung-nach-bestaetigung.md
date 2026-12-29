# ADR-0190: Der Assistent erfährt, was aus seinen Vorschlägen wurde, und macht nach einer Bestätigung weiter

- Status: Angenommen
- Datum: 2026-12-16

## Kontext

Ben, 2026-12-16: „Nach einer Bestätigung durch mich macht der Assistent nicht automatisch weiter, ich vermute hier fehlt ihm eine Rückmeldung.“

Bisher war ein Klick auf „Bestätigen“ für den Assistenten unsichtbar:
- In seinen Verlauf ging nur der Text der Nachrichten. Ob ein Vorschlag bestätigt, abgebrochen oder noch offen war, erfuhr er nie.
- Bei Hevy, Aufgaben und Gewohnheiten führt der Worker die Aktion erst danach aus. Ob es geklappt hatte, wusste er auch auf Nachfrage nicht.

## Entscheidung

1. **Ausgang im Verlauf:** Hat eine Antwort des Assistenten einen Vorschlag, hängt kindly im Verlauf eine kurze Notiz an, die nur das Modell sieht. Sie sagt eines davon:
   - bestätigt und erledigt
   - bestätigt, aber fehlgeschlagen, mit kindlys eigener Fehlermeldung, nie dem Text der Quelle
   - wird noch ausgeführt
   - abgebrochen
   - noch nicht bestätigt
2. **Weitermachen nach der Bestätigung:** Eine Bestätigung legt einen verborgenen Zug der Person an („hat bestätigt“, Art `event`, nie im Chat gezeigt, zählt nicht zum Tageslimit) und eine wartende Antwort des Assistenten.
   - Der Chat zeigt sie sofort als „Denkt nach …“.
   - Der Assistentenprozess beginnt sie erst, wenn der Worker die Aktion ausgeführt hat, längstens 90 Sekunden. Danach antwortet er mit „wird noch ausgeführt“.
3. **Abbrechen startet nichts.** Die nächste Antwort weiß aber, dass abgebrochen wurde.

## Was wir dafür aufgeben

- Jede Bestätigung kostet einen weiteren Aufruf beim Anbieter, auch beim schlichten Eintragen eines Werts.
- Läuft gerade eine andere Antwort, startet keine Rückmeldung. Die Notiz im Verlauf holt das bei der nächsten Frage nach.
