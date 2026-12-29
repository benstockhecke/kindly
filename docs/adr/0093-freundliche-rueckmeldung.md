# ADR-0093: Freundliche Rückmeldung aus den eigenen Daten

- Status: Angenommen
- Datum: 2026-12-07

## Kontext

Ben: Die Seite wirkt statisch; sie soll ansprechend sein, auch nach psychologischen Erkenntnissen. Vorgeschlagen waren vier Dinge: eine Tageskarte, eine Rückmeldung nach Einträgen, ein Wochenrückblick und mehr Bewegung in der Oberfläche. Ben: „Entscheide du.“

## Entscheidung

Gebaut werden die ersten drei. Mehr Bewegung gibt es nur sparsam: weiche Seitenwechsel und hereingleitende Meldungen, beides aus bei „reduzierte Bewegung“. Viel Bewegung wirkt bei Angst oder Depression schnell unruhig.

Die Grundsätze, nach denen die Texte entstehen (`home/review.py`):

- **Kurze, konkrete Rückmeldung zum eigenen Fortschritt** stärkt das Gefühl, etwas bewirken zu können (Selbstwirksamkeit). Zahlenwände tun das nicht.
- **Das Gute zuerst und zuletzt.** Der Wochenrückblick nennt eine Sache zum Im-Blick-Behalten zuerst und endet mit dem, was gut lief. Das Ende prägt die Erinnerung an das Ganze (Peak-End-Regel).
- **Keine Serien, die reißen können**, kein Vergleich mit anderen, keine Vorwürfe. Bei Verschlechterungen steht ein möglicher Grund („Stress, zu wenig Schlaf oder ein Infekt“), keine Wertung.
- **Jeder Satz ist belegt.** Es zählen die letzten sieben vollständigen Tage gegen die sieben davor, in beiden Wochen mindestens vier Tage mit Werten. Die Änderung muss über einer Mindestgröße je Wert liegen, zum Beispiel 15 Minuten Schlaf, 800 Schritte oder 1,5 Schläge Ruhepuls.

Die drei Teile:

1. **Tageskarte** unter der Begrüßung: jeden Tag ein anderer guter Satz aus den Daten. Ohne gute Änderung steht dort, an wie vielen Tagen dieses Monats die Person etwas eingetragen hat, ab drei Tagen. Sonst steht nichts da.
2. **Nach jedem Eintrag** (Werte, Tagebuch): „Gespeichert. Das sind 7 Tage mit Einträgen in diesem Monat.“ Gezählt werden Tage im Monat, keine Serie in Folge.
3. **Widget „Deine Woche“**: im Katalog und in der Grundaufstellung neuer Startseiten. Es zeigt eine Sache im Blick, dann bis zu drei, die gut liefen.

Berücksichtigte Werte: Schlafdauer, Schritte, Ruhepuls, nächtliche HRV, Stimmung, erlebter Stress, verplante Zeit im Kalender, erledigte Aufgaben und eingehaltene Gewohnheiten. Bei Aufgaben und Gewohnheiten gibt es nur die gute Richtung, damit sie nicht wie eine Leistungsbewertung wirken.

## Konsequenzen

- **Bestehende Startseiten** bekommen das Widget nicht von selbst, man fügt es über „Seite anpassen“ hinzu. Die Tageskarte sieht jede Person.
- **Keine Medizin:** Die Sätze beschreiben, sie raten nicht. Bei auffälligen Werten bleibt es bei der bisherigen Tagesaussage mit „Was dir helfen kann“ (ADR-0071).
