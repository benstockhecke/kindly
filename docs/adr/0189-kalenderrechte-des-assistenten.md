# ADR-0189: Kalenderrechte des Assistenten und Termine „zur selben Zeit“

- Status: Angenommen
- Datum: 2026-12-16

## Kontext

Ben, 2026-12-16, bat den Assistenten: „schaue, wann in dem Kalender ‚Planung‘ der Termin hinterlegt ist, und trage zum selben Zeitpunkt in den Kalender ‚kindly‘ einen entsprechenden Termin mit Hinweis auf das konkrete Training ein.“ Der Assistent lehnte ab:
- Er sah keinen Kalender „Planung“. kindly kennt den Kalendernamen jedes Termins, der über das Microsoft-Konto gelesen wird, gab dem Assistenten aber nur den Namen der Quelle („Outlook-Kalender (Microsoft-Konto)“).
- Ein Termin vor 07:00 war nicht möglich: Vorschläge waren auf 07:00–21:00 begrenzt, auch wenn die Person die Uhrzeit nennt.
- Ein Eintrag zur selben Zeit wie ein anderer Termin galt als Überschneidung.

Dazu Ben: „Der Assistent soll Kalendernamen kennen und wissen zu welchem Termin welcher Kalender gehört. Außerdem sollen die Berechtigungen für den Kalenderzugriff für den Assistenten noch einmal eigene Berechtigungen erfordern, die in den Einstellungen festgelegt werden. Ich will einstellen können, in welchem Kalender er lesen und in welchem schreiben darf. Der Assistent hat aber maximal die Berechtigung, die kindly hat.“

## Entscheidung

1. **Jeder Termin trägt seinen Kalender** (`planner/external.py`: `calendar_name`, `calendar_key`):
   - Über das Microsoft-Konto ist das der Name des Kalenders dort, Schlüssel `outlook_write:<Name>`.
   - Ein als Link (iCal) gelesener Kalender ist als Ganzes ein Kalender, Schlüssel = Quelle.
   - kindlys eigener Kalender, in den neue Einträge gehen, hat den Schlüssel `kindly` und trägt den Namen des dafür gewählten Kalenders.
2. **Eigene Rechte in den Einstellungen des Assistenten** (`AssistantSettings.calendars`, `assistant/calendars.py`), pro Kalender „Lesen“ und „Schreiben“:
   - **Obergrenze ist, was kindly selbst darf.** Lesen geht in jedem Kalender, den kindly liest. Schreiben heißt in kindlys Kalender „Einträge anlegen“ und in Outlook-Kalendern mit Schreibrecht „Termine löschen“.
   - Was darüber hinausgeht, wird gar nicht angeboten und auch nicht gespeichert. Ändert sich kindlys Recht später, gilt sofort die neue Grenze.
   - **Ohne Haken darf der Assistent nichts**, auch wenn der Bereich „Termine“ an ist. Der Bereich bleibt der Hauptschalter.
3. **Durchgesetzt wird im Code, nicht im Prompt:**
   - `get_calendar` zeigt nur lesbare Kalender und nennt dazu, was der Assistent wo darf.
   - `find_free_times` zählt nur lesbare Kalender und kindlys eigene Einträge.
   - `propose_appointment` braucht das Recht, Einträge anzulegen.
   - `propose_removal` geht nur in beschreibbaren Kalendern.
   - Beim Bestätigen im Chat wird alles noch einmal geprüft.
   - kindlys eigene Prüfung auf Überschneidungen sieht weiterhin alle Kalender. So kommt nichts auf einen Termin, den der Assistent nicht lesen darf; er erfährt dabei nur, dass es sich überschneidet.
4. **„Zur selben Zeit“:** `propose_appointment` nimmt in `alongside` die Refs von bis zu drei gelesenen Terminen desselben Tages. Diese zählen dann nicht als Überschneidung.
5. **Uhrzeit:** 07:00–21:00 gilt nur noch für die Suche nach freien Zeiten. Eine Uhrzeit, die die Person nennt, darf jede sein.

## Was wir dafür aufgeben

- Wer den Assistenten schon nutzt, muss die Kalender einmal in den Einstellungen anhaken. Bis dahin sieht der Assistent keine Termine. Das ist gewollt: Erlaubt wird ausdrücklich.
- Neue Einträge gehen weiter nur in kindlys Kalender (bzw. den dafür gewählten). In andere Kalender schreibt kindly selbst nicht, also auch der Assistent nicht.
- Ohne Haken bei Outlook („Diese Kalender lesen“) leitet kindly die Kalendernamen aus den gelesenen Terminen ab. Ein Kalender ohne Termine im Zeitraum erscheint dann nicht.
