# ADR-0024: Startseite mit frei anordenbaren Widgets

- Status: Angenommen (2026-12-03, Ben: „Die Startseite als Nutzer soll frei mit Widgets belegbar sein. Werte, Analysen, Zugriffe über Freigaben … die Blöcke sollen (wie bei Squarespace) bis zu einem gewissen Rahmen flexibel sein“; „Bei der Startseite soll es auch Schnelleingabefunktionen als Widget geben.“)
- Datum: 2026-12-03
- Baut auf: [ADR-0019](0019-diagramme-ohne-bibliothek.md), [ADR-0021](0021-analyse-arbeitsflaeche.md)

## Entscheidung

1. **Raster mit 12 Spalten** und festen Zeilen (76 px). Jedes Widget hat Platz und Größe in Rasterzellen, mit Mindest- und Höchstmaß je Art.
   - Im Modus „Seite anordnen“ sind die Zellen sichtbar (wie bei Squarespace). Widgets werden an ihrer Leiste verschoben und an der Ecke rechts unten größer oder kleiner gezogen, jeweils einrastend.
   - **Nie Überlappung:** Die anderen rücken nach unten, dann rückt alles nach oben in freie Plätze. Dieselbe Regel steht in Python (`home/widgets.py`) und im Browser (`home.js`), damit gespeichert wird, was man gesehen hat.
   - Auf schmalen Bildschirmen stehen die Widgets untereinander, in ihrer Reihenfolge; Anordnen gibt es dort nicht.
2. **Widget-Arten:**
   - Wert (letzter Wert, Kleindiagramm, Abweichung vom Median);
   - Diagramm (bis zu vier Werte mit Glättung);
   - Diagramm aus einem Analyse-Tab;
   - Zusammenhänge und auffällige Muster der täglichen Entdeckung;
   - Freigaben und Zugriffe (wer darf was, wann zuletzt angesehen; was andere mit mir teilen);
   - Datenquellen (Status, letzte Daten);
   - **Schnelleingabe:** Gewicht und Körperfett oder ein Laborwert.
3. **Schnelleingabe läuft wie jede Quelle über die Rohdaten** (ADR-0007): neue Datenart „Eigene Messungen“ der Quelle „kindly“ (Bereich Körper), Mapper `kindly/measurement@1`, Herkunft „eigene Angabe“; Laborwerte über den bestehenden Laborweg. Nur objektive Messwerte, kein Tagebuch (ADR-0018 bleibt zurückgenommen).
4. **Speichern:**
   - Das Layout ist JSON je Person (`home_layout`, Datenbank `data`, Row-Level Security, im Export).
   - Verschieben, Größe und Entfernen speichert die Seite sofort. Der Server übernimmt dabei nur Platz und Größe, nie Art oder Einstellungen.
   - Hinzufügen und Einstellungen laufen über Formulare und laden die Seite neu.
   - Jede Einstellung wird geprüft: nur eigene Werte und eigene Tabs.
5. **Darstellung** auf dem Server. Der Browser setzt nur CSS-Variablen für den Platz (CSSOM, CSP-verträglich) und zeichnet die Diagramme mit `boardcharts.js`.
6. Die bisherige, fast leere Startseite entfällt. Die Startbelegung entsteht aus den vorhandenen Werten.

## Was wir dafür aufgeben

- Eine eigene Raster-Logik statt einer Bibliothek (etwa gridstack.js, MIT). Grund: keine neue Abhängigkeit und die strenge CSP; dafür gibt es weniger Komfort (kein Verschieben per Tastatur, keine Animationen).
- Widgets werden beim Laden alle berechnet. Bei vielen Diagramm-Widgets wird die Startseite langsamer.
- Leerräume bleiben, wenn nichts hineinpasst (wie bei gridstack ohne „float“).
