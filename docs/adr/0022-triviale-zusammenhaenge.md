# ADR-0022: Triviale Zusammenhänge allgemein erkennen

- Status: Angenommen (2026-12-02, Ben: „Versuche einmal alle trivialen Zusammenhänge zu filtern. Nicht nur bei Garmin, allgemein“)
- Datum: 2026-12-02
- Baut auf: [ADR-0017](0017-analyse-engine.md), [garmin-begriffe.md](../quellen/garmin-begriffe.md)

## Kontext

Die Entdeckung testet jedes Wertepaar aus verschiedenen Bereichen. Viele Treffer sagen nichts über das eigene Leben, sondern nur, wie die Werte entstehen. Beispiele:
- Stresswert im Wachzustand ↔ aktive Kalorien, Kalorien gesamt, Minuten in Pulszone 3;
- aktive Kalorien ↔ Minuten mit hohem Stresswert;
- Schlafbedarf-Grundwert → Stressminuten 3 Tage später.

Einzelne Regeln je Paar reichen nicht. kindly braucht Klassen, die auch für künftige Quellen gelten.

## Entscheidung

Ein Zusammenhang gilt als **erwartbar**, wenn er in eine dieser Klassen fällt. Er steht dann eingeklappt unter „Außerdem gefunden“, mit Begründung, und nie in der Hauptliste oder auf den Karten.

1. **Bestandteil oder Rechenweg.** Ein Wert ist aus dem anderen berechnet.
   - Abgeleitete Merkmale nennen ihre Zutaten und ihr Zeitfenster (`derived(..., inputs=…, window=…)`), zum Beispiel die Trainingsminuten der letzten 7 Tage (Training und Aktivität, 6 Tage davor). Das gilt automatisch für jedes neue abgeleitete Merkmal.
   - Dazu kommen Rechenwege der Geräte: Body Battery, Schlafwert, Schlafbedarf und der Stresstag, der bis in die folgende Nacht reicht.
2. **Gleiches Messsignal im gleichen Zeitraum.** Werte, die das Gerät aus demselben Puls desselben Tages berechnet (Stress, Kalorien, Intensitätsminuten, Pulszonen, Atemfrequenz, Body Battery, Trainingslast), steigen gemeinsam, sobald der Puls steigt. Für die Nacht gilt dasselbe: Schlafphasen, nächtliche HRV und Schlafpuls stammen aus demselben Signal.
3. **Bekannte Eigenart eines Algorithmus.** Garmin misst während Bewegung keinen Stress und zählt den erhöhten Puls danach stundenlang als Stress. Deshalb sind Bewegung und Garmin-Stresswert desselben Tages erwartbar, am Folgetag nicht mehr.
4. **Dasselbe Ereignis.** Ein Training zählt zur Aktivität des Tages.
5. **Selten veränderte Werte** werden gar nicht getestet. Gemeint sind Grundwerte und gelegentlich aktualisierte Schätzungen wie der Schlafbedarf-Grundwert oder VO2max.
   - Regel: Ein Wert muss sich an mindestens 20 % der aufeinanderfolgenden Messtage ändern.
   - Begründung: Eine Stufenfunktion hat nur wenige Sprünge, und die fallen fast immer mit irgendeinem Trend zusammen.
   - Das Ergebnis nennt diese Werte unter „Über diesen Auftrag“. Das Rezept „Zusammenhänge entdecken“ steigt dafür auf Version 3.

Innerhalb eines Bereichs (Schlafwert und Schlafdauer, HRV und HRV-Wochenmittel, die Stressstufen untereinander) testet die Analyse ohnehin nicht. Das deckt auch Werte ab, die sich zu einer Summe ergänzen.

## Was wir dafür aufgeben

- **Echte Effekte, die mitgefiltert werden.** Ein erwartbarer Zusammenhang kann zusätzlich einen echten Kern haben, etwa wenn Sport tatsächlich auch den erlebten Stress senkt. Er bleibt einen Klick entfernt sichtbar, ist aber nicht mehr hervorgehoben.
- **Gepflegte Listen.** Die Klassen 2 und 3 hängen an Listen von Werten (`DAY_PULSE` usw.). Neue Quellen müssen dort eingetragen werden. Ein Test prüft Beispiele je Klasse.
- **Nicht erfasst:** Mittelbare Trivialitäten über Wochen, etwa wenn ein Wochenmittel jede Tagesbeziehung abgeschwächt wiederholt, und Tragezeit-Effekte bei Werten, die kein Puls sind (Schritte bei kurzem Tragen). Kommen solche Fälle auf, lassen sie sich als weitere Klasse ergänzen.
