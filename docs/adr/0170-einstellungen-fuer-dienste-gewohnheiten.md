# ADR-0170: Einstellungen je Dienst, Gewohnheiten vom Assistenten, Analysen für alle

- Status: Angenommen
- Datum: 2026-12-12
- Anlass: Ben am 2026-12-12: „In ClickUp und Todoist soll der Assistent Aufgaben anlegen können und in Habitify auch Gewohnheiten. Für alle will ich Einstellungen haben, also wo in Outlook in welchem Kalender geschrieben werden darf, wo in ClickUp und Todoist Aufgaben erstellt werden sollen, und was man ansonsten noch einstellen kann (Standard-Erinnerungszeit o. ä.).“ Auf die Rückfragen: „Entscheide selber.“

## Entscheidung

1. **Analysen für alle Konten.**
   - Eine Migration (`core/0017_analysis_for_everyone`) schaltet „Analysen“ einmalig für alle Konten ein, die ihre Themen schon gewählt hatten. Sie läuft je Person in deren eigenem RLS-Kontext.
   - Der Reiter „Analysen“ steht jetzt auch in der einfachen Ansicht. Vorher führte „Auswertungen“ dort immer zu den Selbstversuchen.
2. **Einstellungen je Dienst** (`sources/write_settings.py`):
   - Jeder Adapter nennt seine Felder (`write_fields`). Die Werte stehen in `SourceConnection.options["write"]` und werden beim Speichern und beim Anlegen geprüft. Ein Wert, der nicht mehr geht, fällt auf den Standard zurück.
   - Die Quellenseite zeigt ein einziges Formular für alle Dienste. Die Felder kommen vom Server: `PUT /api/v1/sources/{source}/write-settings`.
   - Projekt bzw. Liste bleibt wie bisher in `options["target"]` (ADR-0091).
   - **Todoist:**
     - Priorität (4 = dringend);
     - Label;
     - Uhrzeit am Fälligkeitstag (`due_datetime` ohne `Z`, also Ortszeit der Person);
     - Erinnerung (`POST /reminders`, relativ). Erinnerungen hängen am Todoist-Tarif: Ohne sie antwortet Todoist mit 403, und die Aufgabe bleibt ohne Erinnerung bestehen.
   - **ClickUp:** Priorität (1 = dringend), Tag, Uhrzeit am Fälligkeitstag.
   - **Habitify:**
     - Bereich: aus den Bereichen der synchronisierten Gewohnheiten. Habitify nennt sie je Gewohnheit, deshalb fehlt ein Bereich ohne Gewohnheit.
     - Erinnerungszeit.
     - Die Tageszeiten (morgens, abends) lässt die Schnittstelle nicht auflisten. Sie fehlen deshalb.
   - Die Einstellungen gelten auch für die Aufgaben und Gewohnheiten des Plans (ADR-0139).
3. **Gewohnheiten vom Assistenten** (`propose_habit`, Bereich „Gewohnheiten“):
   - Der Assistent schlägt eine gute Gewohnheit vor: Titel und Wochentage.
   - Die Person bestätigt per Knopf. Erst dann legt der Worker sie in Habitify an (`POST /v2/habits`), mit Bereich und Erinnerung aus den Einstellungen.
   - Wie bei Aufgaben (ADR-0091) fragt die Web-Rolle nur an. Den Schlüssel hat nur der Worker.
4. **Der Assistent legt nichts direkt an.** Termine, Aufgaben und Gewohnheiten bleiben Vorschläge mit Knopf. Ein missverstandener Satz soll keinen Eintrag in einem fremden Dienst erzeugen.

## Outlook (v0.44.0)

- **Ziel-Kalender** wählbar: der eigene Kalender „kindly“ (Standard) oder einer der Kalender der Person, in die sie schreiben darf (`canEdit`).
  - Die Liste holt der Worker bei jedem Abgleich (`GET /me/calendars`).
  - Beim Wechsel löscht er kindlys Termine im alten Kalender und schreibt sie im neuen neu.
  - Ist der gewählte Kalender dort verschwunden, schreibt kindly wieder in den eigenen.
- **Erinnerung** (`reminderMinutesBeforeStart`) und **Anzeigen als** (`showAs`: beschäftigt, frei, mit Vorbehalt) je Termin. Ganztägige Einträge bleiben „frei“ und ohne Erinnerung.
- **Lesen über Graph** (`calendarView`, ein Monat zurück bis drei Monate voraus). Gelesen werden der Hauptkalender und der in kindly eingestellte Kalender: der eigene „kindly“ oder der gewählte (Ben: „aus dem in kindly konfigurierten Kalender, aber auch aus dem Hauptkalender“). Der Abruf bekommt dafür die Einstellungen der Verbindung mit (`FetchRequest.options`). Die Termine gehen auch an den Assistenten (`get_calendar`, `find_free_times`).
  - Das Lesen ist eine neue Datenart, die erst nach dem Einschalten abgerufen wird (`DataType.opt_in`, `options["opted_in"]`). Die Zusage beim Verbinden („kindly liest von dort nichts“) gilt also weiter, bis die Person es selbst ändert.
  - Termine, die kindly selbst geschrieben hat, zählen beim Lesen nicht als Termine.
  - Die Termine kommen in dieselbe Form wie die iCal-Kalender (ADR-0090) und fließen genauso in die Wochenansicht, die freien Zeiten und die Hinweise.
- Das Recht `Calendars.ReadWrite` reicht für alles, eine neue Zustimmung ist nicht nötig.
- **Ein Eintrag, zwei Wege (v0.46.0):** Die Übersicht zeigt nur „Outlook Kalender“. Dessen Verbinden-Seite bietet zuerst das Microsoft-Konto an (empfohlen), darunter die iCal-Adresse. Die Microsoft-Verbindung erscheint in der Übersicht erst, wenn sie besteht (`offered_by`, `other_way`). Ohne Microsoft-App in der Umgebung gibt es nur iCal.
- **iCal bleibt:** Die Quelle „Outlook-Kalender“ über die geheime iCal-Adresse bleibt neben Graph bestehen. Wer keine Microsoft-Anmeldung will, nutzt sie (Ben: „Ich will iCal und Graph haben“).

## Ziel zentral in den Einstellungen (v0.45.0)

Ben: „Bei ClickUp will ich auch den Workspace, Projekt und Liste und in Todoist den Abschnitt konfigurieren können, aber zentral in den Einstellungen zu der Quelle.“

- **Ein Formular je Quelle:** Wohin Aufgaben gehen, steht jetzt mit den übrigen Einstellungen im selben Formular. Die eigene Auswahl „Projekt bzw. Liste für Aufgaben“ entfällt.
  - Gespeichert wird das Ziel weiter in `options["target"]` (Feld mit `target=True`).
- **Abhängige Auswahlfelder** (`Field.parent`): Jede Auswahl nennt den Wert darüber, zu dem sie gehört. Die Seite zeigt nur, was unter der aktuellen Wahl liegt. Ändert sich eine Wahl, nimmt das Feld darunter die erste passende.
  - **ClickUp:** Workspace, Space, Ordner und Liste. Die Ordner hießen bei ClickUp früher „Projekte“. Eine Liste ohne Ordner liegt direkt im Space, ihr Ordner ist „Kein Ordner“. Die Ebenen stehen in den synchronisierten Listen.
  - **Todoist:** Projekt und Abschnitt. Die Abschnitte ruft kindly mit den Projekten ab (`GET /sections`). Ein Abschnitt, der nicht zum gewählten Projekt gehört, fällt auf „kein Abschnitt“ zurück. Beim Anlegen geht er als `section_id` mit.

## Alternativen

- **Ein Einstellungsformular je Dienst von Hand:** Bei vier Diensten wären das vier Formulare, vier Schnittstellen und vier Prüfungen. Verworfen.
- **Direktes Anlegen durch den Assistenten:** schneller, aber eine falsch verstandene Bitte landet sofort in der Liste anderer. Verworfen.

## Regulatorik

- Zweckbestimmung unverändert, kein Medizinprodukt (grün).
- Titel gehen an Dienste in den USA. Die Person bestätigt jeden Eintrag, und die Hinweise zum Titel bleiben (ADR-0139).
