# ADR-0051: Plan mit Aufgaben, Notizen für die nächste Stunde, Fachseite „seit deinem letzten Blick“

- Status: Angenommen (Ben 2026-12-04)
- Datum: 2026-12-04

## Kontext

Fachleute wollen mehr vorschlagen als Kalendertermine: Hausaufgaben (Skills üben), Messaufträge („14 Tage Blutdruck morgens und abends“) und Fragebögen in Abständen. Personen wollen ihrer Therapeutin etwas für die nächste Stunde mitgeben. Fachleute wollen vor einem Termin sehen, was seit dem letzten Mal passiert ist.

## Entscheidung

1. **„Mein Plan“** (App `careplan`, Modell `Task`): drei Arten von Aufgaben.
   - **Aufgabe:** an Wochentagen, mit Uhrzeit zum Erinnern, abhaken.
   - **Messen:** ein Wert aus einer festen Liste (Blutdruck systolisch und diastolisch, Ruhepuls, Gewicht, Temperatur, Blutzucker) zu Uhrzeiten für eine Zahl von Tagen. Ein gemessener Wert erledigt den Termin von selbst.
   - **Fragebogen:** alle 7, 14 oder 30 Tage.
   - Titel und Notiz sind verschlüsselt.
   - Jede aktive Aufgabe bringt ihre Erinnerung mit (ADR-0048). Endet die Aufgabe oder wird sie abgelehnt, verschwindet die Erinnerung.
   - Die Seite ist vom Kalender und von „Heute“ aus erreichbar, die Formulare sind aufklappbar.
2. **Vorschläge von Fachleuten** auf demselben Weg wie die Kalender-Vorschläge (ADR-0046):
   - gleiche Erlaubnis `suggest_plan`, jetzt mit dem Text „Kalendereinträge und Aufgaben für meinen Plan“;
   - gleiche Datenbank-Regeln: Die Fachperson sieht, legt an und zieht zurück nur eigene, wartende Vorschläge;
   - die Person nimmt an oder lehnt ab. Die Startseite zeigt einen Hinweis.
   - **Fortschritt für die Fachperson:** `done_days` (abgehakte Tage) und, bei Messaufträgen, Tage mit Wert. Werte zählen nur, wenn der Bereich geteilt ist; die Datenbank entscheidet.
3. **Notizen für die nächste Stunde** (`ShareNote`):
   - verschlüsselt, an eine aktive Kontofreigabe gebunden;
   - die Person schreibt und löscht sie auf der Übersicht „Psyche“;
   - die lesende Person liest sie per Datenbank-Regel, solange die Freigabe aktiv ist;
   - **kein Chat, keine Antwortpflicht.** Das sagt der Text ausdrücklich, damit keine falsche Erwartung entsteht.
4. **Fachseite „Seit deinem letzten Blick“:**
   - zeigt neue Notizen, Fragebogenwerte (die Frage zur Selbstverletzung nur mit „Drang“) und die Zahl der Tagebuchtage;
   - Bezug ist der letzte Besuch, mindestens eine Stunde zurück;
   - außerdem **Laborwerte im Verlauf**: eine Zeile je Wert, eine Spalte je Befundtag (die letzten sechs), wenn „Laborwerte“ geteilt ist.

## Alternativen

- **Aufgaben im Kalender (PlanEntry) statt eigenes Modell:** Kalendereinträge haben keine Laufzeit, keinen Fortschritt und keine Messwerte. Ein eigenes Modell hält beides einfach.
- **Chat:** abgelehnt (siehe Gespräch vom 2026-12-04). Haftung, Erwartung an Erreichbarkeit, Krisen.

## Konsequenzen

- Neue Werte im Katalog: Blutdruck systolisch/diastolisch, Körpertemperatur und selbst gemessener Blutzucker, im Bereich „Vitalwerte“ unter „Manuelle Eingaben“.
- Der spätere KI-Assistent schlägt über dasselbe Modell vor (`origin` = assistant).
