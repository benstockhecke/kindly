# ADR-0048: Erinnerungen

- Status: Angenommen (Ben 2026-12-04)
- Datum: 2026-12-04

## Kontext

Tagebuch, Medikation, Messaufträge und Fragebögen leben davon, dass man daran denkt. Ohne Erinnerung schlafen sie ein. kindly hat keinen Push-Dienst, und der Worker darf die Konten-Datenbank nicht sehen (ADR-0008).

## Entscheidung

1. **Modell `Reminder`** (Datenbank „data“, RLS nur eigene Zeilen):
   - Uhrzeiten, Wochentage (keine = täglich), Zeitraum, „auch per E-Mail“, pausierbar.
   - Worum es geht, liest kindly aus der Sache selbst (`kind` und `ref`). Eigene Texte sind verschlüsselt.
   - `ReminderMark` hält je Termin fest: erledigt, zurückgestellt oder gemailt.
2. **Arten als Register** (`reminders/kinds.py`):
   - Jede Art sagt, wie der Termin heißt, wohin er führt und ob er durch die Sache selbst schon erledigt ist. Beispiel: Ein Tagebucheintrag ab einer Stunde vor der Uhrzeit erledigt den Check-in.
   - Eingebaut sind „Check-in im Tagebuch“ und „Eigene Erinnerung“. Medikation, Aufgaben und Fragebögen melden ihre Arten selbst an.
3. **Anzeige:**
   - Fällige Termine erscheinen im Widget „Heute“, mit Haken zum Erledigen.
   - Die Kopfzeile zeigt auf jeder Seite einen Hinweis „n fällig“.
   - Die Seite „Erinnerungen“ ist vom Kalender und von „Heute“ aus erreichbar.
4. **E-Mail:**
   - Der Hausmeister-Dienst kennt beide Datenbanken (Rolle owner, je Pseudonym im RLS-Kontext). Er prüft alle 5 Minuten, ob in der letzten halben Stunde Termine fällig wurden, die per E-Mail erinnern sollen.
   - Er schickt höchstens eine E-Mail je Person und Lauf, und keinen Termin zweimal.
   - **Die E-Mail sagt nie, worum es geht.** Ein Postfach ist kein Ort für Gesundheitsdaten.

## Alternativen

- **Web-Push** mit Service Worker und VAPID: Das braucht eine neue Abhängigkeit, HTTPS mit echtem Zertifikat und einen Push-Dienst. Es kommt mit der Produktions-VM in Frage.
- **Versand durch den Worker:** Dann bräuchte der Worker Zugriff auf E-Mail-Adressen, und das widerspricht der Trennung aus ADR-0008.
- **Erinnerungstext in der E-Mail:** bequemer, aber ein Datenschutzrisiko (geteilte Postfächer, Sperrbildschirm-Vorschau).

## Konsequenzen

- Auf kindly-dev landen die E-Mails in Mailpit; echter Versand kommt mit SMTP.
- Der Hausmeister-Dienst läuft jetzt alle 5 Minuten. Die täglichen Aufgaben macht er weiter einmal in 24 Stunden.
