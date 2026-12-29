# ADR-0176: Rückfragen des Assistenten, Chat-Widget und Widget des Assistenten

- Status: Angenommen (von Claude entschieden, an Ben delegiert)
- Datum: 2026-12-13
- Anlass: Ben am 2026-12-13: „Es sollte ein Assistenten-Chat-Widget geben. Der Assistent soll die Möglichkeit haben, je nach Bedarf auch Fragen zu stellen, die man einfach beantworten kann mit Klick auf Buttons, oder der Eingabe von Text/Zahlen. Außerdem soll der Assistent ein Widget haben, welches er dynamisch füllen kann (Empfehlungen, Rückfragen oder Ähnliches).“

## Entscheidung

1. **Rückfragen** (Werkzeug `ask_person`):
   - Eine Frage je Antwort des Assistenten, beantwortbar mit einem Tipp auf eine von 2 bis 6 Antworten, mit einem kurzen Text oder mit einer Zahl samt Einheit.
   - Die Antwort geht als nächste Nachricht der Person in den Chat (`reply_to`). Die Frage zeigt danach die gegebene Antwort statt der Knöpfe.
   - Das gilt im Chat-Fenster der Seiten (`assistant.js`) und in den Widgets gleich.
2. **Chat-Widget** (`assistant_chat`):
   - Derselbe Chat wie im Fenster unten rechts, über eine neue API (`GET`/`POST /api/v1/assistant/chat`).
   - Senden und der Zustand des Chats sind eine gemeinsame Funktion für Fenster und Widget (`views.send_text`, `views.chat_state`); Regeln wie Tageslimit, Krisenhinweis und zweiter Faktor gelten also gleich.
   - Vorschläge zum Bestätigen (Eintrag, Aufgabe, Termin) bestätigt die Person im Chat-Fenster. Das Widget weist darauf hin.
3. **Widget des Assistenten** (`assistant_board`, Werkzeug `set_board`):
   - Der Assistent legt dort bis zu vier Karten ab (fette Kernaussage, darunter die Begründung) und höchstens eine Rückfrage. Der Titel ist frei. Jeder neue Inhalt ersetzt den alten.
   - Gespeichert als eigene Nachricht der Art `board`, verschlüsselt wie der Chat, nie im Chat gezeigt.
   - Gefüllt wird es im Chat (auf Bitte oder wenn der Assistent es für sinnvoll hält), bei der morgendlichen Analyse (ADR-0172) und bei der täglichen Bemerkung, wenn „Darf sich von selbst melden“ an ist.
4. Für die eigenen Worte des Assistenten (Frage, Karten) gilt nur eine schlichte Bereinigung: unsichtbare Zeichen raus, eine Zeile, gekürzt. Die strenge Prüfung für fremde Namen (`foreign.clean`) würde normale Sätze wie „Antworte kurz …“ verstecken.

## Alternativen

- **Fragebögen mit mehreren Fragen auf einmal:** Das wäre näher an einem Formular, das Ben nicht wollte („je nach Bedarf“). Eine Frage je Antwort hält das Gespräch leicht.
- **Ein festes Widget mit fester Struktur:** Weniger flexibel als „dynamisch füllen“. Verworfen.

## Regulatorik

- Keine neue Zweckbestimmung, kein Medizinprodukt (grün). Die Regeln des Assistenten (ADR-0144, ADR-0145) gelten für Fragen und Karten gleich.
- Keine neuen Empfänger. Antworten auf Rückfragen gehen wie jede Chat-Nachricht an den Anbieter der Person.

## Nachtrag 2026-12-17: Rhythmus des Widgets

Ben: „in den Widget-Einstellungen einstellen, in welchem Intervall der Assistent das Widget ändern soll“, präzisiert: „soll eher als Option für den Assistenten dienen … es muss nicht zwanghaft neu gebaut werden, aber der Assistent sollte in dem Intervall einmal prüfen“ und „eher jede Stunde, alle paar Stunden“.

- Einstellung „Prüfen“ am Widget: jede Stunde, alle 2, 3, 6 oder 12 Stunden, oder nur mit der Morgenanalyse (Standard).
- Gespeichert wird sie beim Widget **und** in den Einstellungen der Morgenanalyse (`AssistantSettings.morning["board_hours"]`). Grund: Der Assistent-Prozess darf die Startseite (`home`, eine Schicht höher, ADR-0098) nicht lesen; `home` reicht den Wert beim Speichern nach unten weiter.
- Eine Prüfung ist ein eigener stiller Durchgang (`assistant/rhythm.py`, Nachrichtenart `board_check`). Der Assistent bekommt alles, was er im Chat hat, und schaut auf das Widget. Passt es noch, ruft er `keep_board` auf, und die Prüfung wird am Widget vermerkt (`checked`). Sonst baut er es mit `set_board` neu. Im Chat erscheint nichts.
- Wann geprüft wird: nur tagsüber, nach der Morgenanalyse des Tages und vor 22 Uhr; nie, während eine andere Antwort läuft; höchstens 16-mal am Tag; nur, wenn es schon ein Widget gibt. Der Takt zählt ab dem letzten Bau oder der letzten Prüfung.
- Kosten: Jede Prüfung ist eine Anfrage an den KI-Anbieter der Person. Der Dialog sagt das.
- Keine Sperre und kein automatisches Ablaufen: Der Assistent darf das Widget jederzeit ändern, wenn sich Wichtiges geändert hat, und im Chat auf Bitte. Ein Widget verschwindet nur mit einem eigenen Ende (`until`).
- Verworfen (erste Fassung von v0.68.0): Takt in Tagen, das Widget danach ausblenden und unaufgeforderte Änderungen dazwischen sperren. Das hätte ein noch passendes Widget erzwungen neu gebaut und ließ keine Prüfung über den Tag zu.
