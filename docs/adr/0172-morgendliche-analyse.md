# ADR-0172: Morgendliche Analyse und Widget „Empfehlungen“

- Status: Angenommen (von Claude entschieden, an Ben delegiert)
- Datum: 2026-12-13
- Anlass: Ben am 2026-12-13: „Ich will ein Widget haben, in dem der Assistent Empfehlungen ausspricht, für heute, die Woche und im Allgemeinen. Dazu soll er jeden Morgen kurz nach dem Aufstehen (Uhrzeit oder Schlaferkennung) eine kurze Analyse fahren können. Diese Funktion soll in den Einstellungen des Assistenten de-/aktivierbar und konfigurierbar sein.“
- Geändert durch: [ADR-0185](0185-morgenanalyse-ist-der-assistent.md)

## Entscheidung

1. **Einstellung** im Abschnitt „Morgendliche Analyse“ der Assistent-Einstellungen. Gespeichert in `AssistantSettings.morning`:
   - an oder aus (Standard: aus);
   - wann: „nach dem Aufwachen“ (Standard) oder „zu einer festen Uhrzeit“;
   - die Uhrzeit, beim Aufwachen als spätester Zeitpunkt (Standard 09:00);
   - für welche Zeiträume: heute, diese Woche, allgemein.

   Nach dem Einschalten bietet die Seite an, das Widget mit einem Klick auf die Startseite zu legen. Selbst legt sie es nicht hin, weil der Assistent eine Schicht unter der Startseite liegt (ADR-0098).
2. **Schlaferkennung:** Aufgewacht ist die Person, sobald für heute eine Schlafdauer vorliegt (`loinc:93832-4`, egal von welcher Quelle). Ihr Ende ist die Aufwachzeit. Die Analyse startet 10 Minuten danach, nie vor 04:00 Uhr und spätestens zur eingestellten Uhrzeit. Bis die Uhr synchronisiert, vergeht meist schon etwas Zeit; „kurz nach dem Aufstehen“ heißt also: sobald die Nacht in kindly angekommen ist.
3. **Wer startet:** Der Assistenten-Prozess prüft jede Minute (`assistant/morning.py: schedule`). Dafür darf die Datenbankrolle `kindly_worker` neu:
   - die Einstellungen genau der Personen sehen, die die Analyse eingeschaltet haben (Policy `worker_morning`);
   - im Kontext der Person eine wartende Nachricht anlegen (`INSERT` auf `assistant_message`);
   - die Zeitzone der Person lesen (`profile_settings.time_zone`).

   Die Analyse ist eine Nachricht der Art `morning`. Der Prozess beantwortet sie wie eine Chat-Nachricht, sie erscheint aber nie im Chat.
4. **Die Analyse:**
   - Der Assistent liest wie bei der täglichen Bemerkung (R-04, ADR-0106) nur die erlaubten Alltagsbereiche. Dazu kommen Termine und Aufgaben, damit er den Tag einplanen kann. Vitalwerte, Stimmung, CPAP und Labor liest er ungefragt nicht.
   - Keine Recherche im Netz, das hält die Kosten klein.
   - Die Antwort ist JSON mit höchstens drei Sätzen je Zeitraum. Die Empfehlungen des letzten Mals gehen mit, damit „Woche“ und „Allgemein“ stabil bleiben.
   - Ist die Antwort nicht lesbar, bleibt die letzte Analyse stehen.
5. **Widget „Empfehlungen“** (`advice`):
   - Es zeigt die neueste Analyse der letzten 7 Tage mit Zeitpunkt, gegliedert nach heute, diese Woche und allgemein.
   - „Jetzt analysieren“ startet eine Analyse von Hand (`POST /api/v1/home/advice`), höchstens drei am Tag einschließlich der morgendlichen. Solange eine läuft, fragt die Seite alle 5 Sekunden nach.

## Alternativen

- **Start beim Öffnen der Startseite** (wie die tägliche Bemerkung): ohne neue Rechte für den Worker. Die Empfehlungen wären aber erst eine Minute nach dem Öffnen da, und Ben will sie fertig vorfinden. Verworfen.
- **Alle Bereiche lesen:** mehr Inhalt, aber eine ungefragte tägliche Auswertung von Vitalwerten rückt kindly näher an ein Überwachungsprodukt (MDR). Verworfen. Wer dazu etwas wissen will, fragt im Chat.
- **Fester Plan des Servers (Cron) je Person:** mehr Teile; die Minutenschleife des Assistenten-Prozesses reicht.

## Konsequenzen

- Ein Aufruf am Morgen mit dem Schlüssel der Person, dazu bei Bedarf bis zu zwei von Hand. Die Kosten trägt die Person über ihren eigenen Schlüssel.
- Die Nachrichten der Analyse fallen wie der Chat nach 90 Tagen weg.

## Regulatorik

- Zweckbestimmung unverändert: Empfehlungen zum Alltag aus den eigenen Daten, kein Medizinprodukt (grün). Die Regeln des Assistenten (ADR-0144, ADR-0145) gelten unverändert.
- Keine neuen Empfänger. Die Daten gehen wie im Chat an den Anbieter der Person (Einwilligung nach ADR-0103 nötig).

## Nachtrag 2026-12-14

Die Beschränkung auf Alltagsbereiche ist aufgehoben: Die Morgenanalyse läuft mit dem vollen Kontext des Chats ([ADR-0185](0185-morgenanalyse-ist-der-assistent.md)).
