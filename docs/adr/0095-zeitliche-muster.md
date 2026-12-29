# ADR-0095: Zeitliche Muster: Wochentag, Jahreszeit, Zyklus

- Status: Angenommen
- Datum: 2026-12-07
- Geändert durch: [ADR-0105](0105-statistik-kalibriert.md), [ADR-0165](0165-analysearchitektur.md)

## Kontext

Ben: Mit Mustern sind eher zeitliche Muster gemeint. Beispiele für Fragen, die jemand stellen könnte:

- Schläft jemand freitags mehr?
- Ist die Stimmung in einer Phase des Zyklus schlechter?
- Gibt es gedrückte Phasen immer im Winter?

Wissenschaftlich fundiert soll es sein, Triviales soll nicht vorkommen.

## Entscheidung

Ein eigenes Modul `analysis/timing.py` läuft mit der täglichen Suche nach Zusammenhängen. Auf der Seite der Analysen gibt es einen neuen Abschnitt „Zeitliche Muster“ mit einfachen Sätzen.

- **Wochentag:**
  - Die Wochentage unterscheiden sich deutlich (Kruskal-Wallis, p < 0,001).
  - Jeder Wochentag hat mindestens 8 Werte.
  - Der Abstand zwischen höchstem und niedrigstem Wochentag ist mindestens eine halbe Standardabweichung.
- **Jahreszeit:**
  - Verglichen wird Winter (Dezember bis Februar) mit Sommer (Juni bis August), jeweils mit mindestens 20 Tagen.
  - Das muss in mindestens zwei Jahren gelten, jedes Jahr in dieselbe Richtung, und mindestens eine halbe Standardabweichung ausmachen.
  - Ein einzelnes Jahr reicht nicht, denn das könnte ebenso ein Trend sein. Saisonale Stimmungsschwankungen bis hin zur saisonal abhängigen Depression sind gut beschrieben.
  - **Korrektur ([ADR-0105](0105-statistik-kalibriert.md)):** Die Annahme „jedes Jahr in dieselbe Richtung schließt einen Trend aus“ war falsch. Ein stetig steigender Wert ist jeden Sommer höher als im Winter davor, ein fallender jeden Sommer niedriger. Jetzt wird vorher der Trend entfernt, und auch Sommer gegen den folgenden Winter muss passen.
- **Zyklus:**
  - Verglichen werden die fünf Tage vor der Periode mit den Zyklustagen 6 bis 12, in Zyklen von 21 bis 40 Tagen.
  - Nötig sind mindestens 3 Zyklen mit Werten in beiden Abschnitten, mindestens 80 % davon in dieselbe Richtung, und eine halbe Standardabweichung Abstand. **Geändert (ADR-0105):** mindestens 6 Zyklen und ein Vergleich mit dem Zufall.
  - Prämenstruelle Veränderungen von Stimmung und Beschwerden (PMS, schwer: PMDS) sind gut belegt. kindly zeigt aber nur, was die eigenen Daten sagen.
  - Die Periodenbeginne stammen aus denselben Blutungs-Einträgen wie im Zyklus-Kalender (ADR-0053).
- **Ausgenommen sind triviale Werte:** Wetter, Kalender und die Zykluswerte selbst. Beispiele: Am Wochenende sind weniger Termine, im Winter ist es kälter.

## Konsequenzen

- Die bisherigen „Auffälligen Muster“ (Niveauwechsel, Trend, Rhythmus) bleiben als eigener Abschnitt bestehen.
- Neue Ergebnisse zeigen sich erst nach dem nächsten täglichen Lauf.
- Die Jahreszeit braucht mindestens zwei Winter und zwei Sommer mit Daten.
