# ADR-0169: Datei-Quellen von Hand, eigene Anweisung an den Assistenten, Kachelhöhe nach Breite

- Status: Angenommen
- Datum: 2026-12-12

## Kontext

Ben am 2026-12-12:

- „Analysen sollte bei allen neuen Nutzern automatisch aktiviert sein.“
- „Wenn ich so ein Widget verbreitere, will ich, dass die Höhe entsprechend angepasst wird, bzw. plus minus eine Stufe Toleranz habe.“
- „Bei dem Akute-Beschwerden-Widget will ich max. 3 Felder haben, diese will ich auswählen können.“
- „Obwohl Apple nicht aktiviert ist, habe ich den Uploadbutton in den Schnelleingaben. Vielleicht macht es Sinn, Geräte, die nur auf Upload setzen, manuell zu aktivieren oder deaktivieren.“
- „Außerdem will ich als Nutzer die Möglichkeit haben, einen allgemeinen Preprompt in den Einstellungen einzustellen.“

## Entscheidung

1. **„Analysen“ ist für neue Konten an.** Das Modul steht in `DEFAULT`, und die erste Themenwahl behält es. Wer es danach ausschaltet, bei dem bleibt es aus.
2. **Kachelhöhe:**
   - Wird eine Kachel breiter oder schmaler gezogen, bekommt sie genau so viele Stufen, wie ihr Inhalt bei der neuen Breite braucht.
   - Sonst gilt weiter: nie weniger als der Inhalt, höchstens eine Stufe mehr.
   - Reine Textkacheln dürfen dafür 2 statt 3 Stufen hoch sein. Grafiken bleiben, wie angeordnet.
   - Gespeichert wird nur noch die Antwort auf das zuletzt gesendete Layout. Eine ältere, später eintreffende Antwort holte vorher eine alte Anordnung zurück.
3. **„Akute Beschwerden“ als Schnelleintrag:**
   - bis zu drei Felder, gewählt aus allen Symptomen und der Temperatur;
   - Standard: Schnupfen, Halsschmerzen, Temperatur.
4. **Datei-Quellen werden eingeschaltet** (Apple Health, ResMed, LibreView).
   - Einschalten heißt: Die Quelle bekommt eine Verbindung, über einen Knopf auf der Upload-Seite oder beim ersten Upload.
   - Erst dann steht ihre Kachel unter „+ Eintragen“, bei ResMed und LibreView zusätzlich nur mit dem passenden Modul.
   - Trennen schaltet sie wieder aus. Die Upload-Seite bleibt über ihre Adresse erreichbar.
   - Das Einschalten geht nur per Formular (POST), damit ein vorab geladener Link nichts verändert.
5. **Eigene allgemeine Anweisung an den Assistenten:**
   - Das Feld steht in den Einstellungen des Assistenten, höchstens 2.000 Zeichen.
   - Gespeichert wird sie verschlüsselt mit dem Notizschlüssel, wie der Chat.
   - Im Systemtext steht sie im Teil der Runde, nicht im festen Charakter: als Wunsch der Person, dem der Assistent folgt, solange er nicht gegen die Regeln davor geht (Sicherheit, Notfälle, Zweck von kindly).

## Alternativen

- **Datei-Quellen immer anzeigen** (bisher): Wer kein iPhone hat, sieht trotzdem Apple Health. Verworfen.
- **Ein eigener Schalter „aktiv“ für Datei-Quellen:** Die Verbindung ist schon der Ort, an dem Quellen an und aus sind. Ein zweiter Zustand wäre doppelt.
- **Die eigene Anweisung im festen Teil des Systemtexts:** Damit stünde sie auf einer Stufe mit den Sicherheitsregeln. Verworfen.

## Konsequenzen

- Wer Apple Health schon hochgeladen hat, hat eine Verbindung und sieht die Kachel weiter. Neue Personen schalten die Quelle einmal ein.
- Kacheln, die bisher mit einer Mindesthöhe von 3 Stufen gespeichert sind, bleiben so, bis sie neu angeordnet werden.

## Regulatorik

- Zweckbestimmung unverändert, kein Medizinprodukt (grün).
- Die eigene Anweisung kann die Sicherheitsregeln des Assistenten nicht aushebeln. Die Antwort bei einer akuten Krise (ADR-0144) steht davor.
