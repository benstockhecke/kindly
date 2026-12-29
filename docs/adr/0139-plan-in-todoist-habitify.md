# ADR-0139: Aufgaben des Plans in Todoist und Habitify, in beide Richtungen

- Status: Angenommen (Todoist, Habitify); ClickUp offen
- Datum: 2026-12-09
- Anlass: Ben am 2026-12-09: „Ich will in Zukunft Aufgaben und Gewohnheiten mit verschiedenen Integrationen teilen können. Also ClickUp, Todoist, Habitify etc.“ Auf die Wahl zwischen „nur senden“, „beide Richtungen“ und „Kalender-Abo“: „1. b“.

## Kontext

- Todoist und ClickUp liest kindly schon als Zahlen (offen, überfällig, erledigt, ADR-0091). Einzelne Aufgaben legt kindly dort nach Bestätigung an.
- Habitify liest kindly als Tagebuch der Gewohnheiten (ADR-0092).
- Die Aufgaben des Plans (Übung, Messen, Training) lebten bisher nur in kindly.

## Entscheidung

- **Verbinden:** Bei einer laufenden Aufgabe des Plans wählt die Person „Auch in einer anderen App“, dann den Dienst und den Titel dort.
  - Voreingestellt ist der Titel in kindly. Die Person kann einen neutraleren wählen, weil andere die Liste sehen können.
  - Todoist: eine wiederkehrende Aufgabe im Projekt, das für kindly gewählt ist (`due_string` „every mon, thu at 17:00“, Sprache Englisch).
  - Habitify: eine gute Gewohnheit an den Wochentagen des Plans (`POST /v2/habits`, `occurrence` weekDays; Habitify zählt den Sonntag als 0).
- **Abgehakt in kindly:** Der Worker markiert die Aufgabe dort als erledigt.
  - Todoist: `tasks/{id}/close`. Bei einer wiederkehrenden Aufgabe springt sie damit auf den nächsten Termin.
  - Habitify: `habits/{id}/logs/complete` mit dem Tag; 409 heißt „schon erledigt“.
  - Ist der Tag dort schon erledigt, schickt kindly nichts. Sonst würde Todoist einen Termin überspringen.
- **Erledigt im Dienst:** Die synchronisierten Rohdaten (Todoists erledigte Aufgaben, Habitifys Tagebuch) liest kindly, wenn der Plan gezeigt wird. Diese Tage hakt kindly ab, ab dem Start des Plans und bis heute.
- **Was übertragen wird:** Nur „erledigt“ geht in beide Richtungen, „nicht erledigt“ nicht. Einen Haken zurückzunehmen gilt nur dort, wo man es tut.
- **Was kindly nicht tut:** kindly löscht dort nie etwas. „Verbindung beenden“ lässt Aufgabe oder Gewohnheit stehen.
- **Technik:**
  - Die Verbindungen stehen als `SourceAction` (`link_task`, `unlink_task`, `complete_task`) mit der Aufgaben-UID als `ref`. Die ID im Dienst steht im Ergebnis.
  - Die Web-Rolle fragt nur an und liest Rohdaten. Nur der Worker kennt den Schlüssel (wie ADR-0056).
  - Die Adapter haben dafür `links`, `create_recurring`, `complete` und `done_days`.

## Was wir dafür aufgeben

- **Verzögerung:** „Erledigt“ aus dem Dienst kommt erst nach der nächsten Synchronisierung an. Bei Habitify ist das der Tagesabruf mit drei Tagen Überlappung.
- **ClickUp** kann über seine Schnittstelle keine Wiederholung anlegen, und Status-Namen sind dort je Liste verschieden. ClickUp bleibt deshalb vorerst bei „einzelne Aufgabe anlegen“.
- **Spätere Änderungen:** Ändert die Person Tage oder Uhrzeit in kindly, ändert sich der Eintrag im Dienst nicht mit. Dann Verbindung beenden und neu einrichten.
- **Datenschutz:** Titel gehen an Dienste in den USA. Deshalb wählt die Person den Titel selbst, und der Hinweis steht direkt am Formular.
