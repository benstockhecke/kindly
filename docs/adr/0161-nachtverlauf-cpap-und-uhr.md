# ADR-0161: Nachtverlauf von CPAP und Uhr

- Status: Angenommen
- Datum: 2026-12-11
- Ergänzt: ADR-0015 (gemeinsames Modell), ADR-0016 (Verknüpfung von CPAP- und Uhr-Nächten), ADR-0160 (Uploads in Teilen)

## Kontext

Von der Karte des CPAP-Geräts nutzte kindly nur die Tageszusammenfassung (`STR.edf`). Ereignisse (`EVE`, `CSL`), Druck und Leckage (`PLD`) sowie Sauerstoff und Puls mit Fingersensor (`SA2`) wurden gespeichert, aber nicht übersetzt. Anforderung vom 2026-12-11:

- Diese Daten sollen übernommen werden.
- Der Nachtverlauf mit den Daten der Uhr soll dazukommen.
- Die neuen Werte sollen genauso analysiert werden wie alle anderen.

## Entscheidung

1. **Ordner-Upload:** Es bleibt nur noch die Atemflusskurve (`BRP`, 25 Werte pro Sekunde) weg, nicht mehr `PLD`, `SA2` und `SAD`. `BRP` ist der größte Teil der Karte; für einen Verlauf nach Minuten wird sie nicht gebraucht.
2. **Neuer Datentyp `night`:** ein Datensatz je Therapienacht. Er enthält:
   - die Maskenzeiten mit Leckage, Druck und Atemfrequenz Minute für Minute (Median je Minute);
   - mit Fingersensor auch Sauerstoff und Puls;
   - die Atemereignisse mit lokaler Uhrzeit und die Minuten periodischer Atmung;
   - Werte außerhalb eines plausiblen Bereichs werden leer gelassen.
3. **Werte je Nacht** (Mapper `resmed/night`), am Therapietag wie der AHI:
   - Ereignisse gezählt nach Art: obstruktiv, zentral, Hypopnoe, nicht zugeordnet;
   - Minuten periodischer Atmung;
   - Median von Leckage, Druck und Atemfrequenz;
   - Minuten mit großer Leckage, über 24 l/min (die Grenze, die ResMed selbst für „große Leckage“ nennt);
   - mit Fingersensor Sauerstoff im Mittel und in der niedrigsten Minute, Puls im Mittel.
   - **Analysen:** Alle diese Werte sind Begriffe im Katalog und damit Merkmale der Analysen wie alle anderen. Als CPAP-Werte gilt für sie die Regel für Therapiewerte (ADR-0071).
   - **Bekannte Zusammenhänge:** Zwei Paare sind als selbstverständlich hinterlegt, damit sie nicht als Entdeckung erscheinen. Die Ereignisse und der AHI hängen zusammen, weil der AHI aus ihnen berechnet ist. Der Median der Leckage und ihr 95. Perzentil hängen zusammen, weil sie aus derselben Kurve stammen.
4. **Seite „Verlauf der Nacht“** (`/values/nights/<Tag>/`, verlinkt aus „Nächte“). Auf einer Zeitachse stehen:
   - Schlaf (Uhr) und Maske auf (CPAP) als Balken;
   - die Ereignisse als Striche nach Art;
   - darunter je eine Kurve für Leckage, Druck, Atemfrequenz, Puls und Sauerstoff, von Gerät und Uhr getrennt.
   - Die Daten werden aus den Rohdatensätzen der Person gelesen (Zeilensicherheit), wie die Energieseite den Puls liest.

## Nachtrag 2026-12-11: die Form der Seite

Ben: „Die Ansicht ist in ihrer Darstellung und ihrem Format nicht gelungen.“ Die erste Fassung hatte eine Grafik mit Balken und Strichen ohne Beschriftung der Zeilen und darunter einzelne Kurven ohne Skala. Neu, nach den Regeln für Diagramme (dataviz):

- **Kennzahlen oben:** Maske auf, Schlaf laut Uhr, Atemereignisse, Minuten großer Leckage, niedrigste Sättigung. Jede Zahl nennt ihre Quelle.
- **Zeilen auf einer gemeinsamen Zeitachse:**
  - Links steht der Name jeder Zeile mit Einheit, rechts ihre Skala mit runden Werten.
  - Die Stundenachse beginnt und endet zur vollen Stunde, Hilfslinien je Stunde laufen durch alle Zeilen.
  - Schlaf und Maske sind Balken mit ihren Uhrzeiten.
  - Jede Art von Ereignis hat eine eigene Zeile mit ihrer Anzahl. Die Art steht also im Namen der Zeile, nicht nur in einer Farbe.
  - Je Größe gibt es eine Zeile mit eigener Skala. Puls und Sauerstoff zeigen Gerät und Uhr in derselben Zeile: gleiche Einheit, zwei Linien, eine Legende.
- **Farben:** Gerät blau, Uhr orange, die Plätze 1 und 2 der Referenzpalette. Für helle und dunkle Darstellung sind sie mit dem Prüfskript gegen kindlys Flächen geprüft. Orange liegt auf Weiß unter 3:1; die Legende und die Tabelle tragen die Zuordnung deshalb mit.
- **Fadenkreuz:** Es zeigt alle Werte zu einer Uhrzeit, in der Zeitzone der Person, auch mit den Pfeiltasten.
- **Tabelle:** Darunter steht der Median jeder Stunde und die Zahl der Ereignisse.
- **Keine Inline-Stile:** Die Content Security Policy lässt keine `style`-Attribute zu. Alle Lagen sind deshalb SVG-Koordinaten mit Punkt, nie mit dem deutschen Komma.

## Grenzen

- **Keine Bewertung:** Es gibt keine Grenzlinien, und nichts wird aus einer Quelle über die andere berechnet. Kennzahlen wie „Ereignisse mit Sauerstoffabfall“ oder ein Sauerstoff-Entsättigungsindex wären eine Bewertung und lägen im medizinischen Bereich. Sie brauchen einen medizinischen Teil und Bens Entscheidung.
- **Schlafphasen der Uhr:** kindly holt von Garmin die Phasen bisher nur als Summen der Nacht. Mit Uhrzeit liefert sie ein anderer Garmin-Abruf, dessen Aufbau erst mit `probe` gegen die laufende Schnittstelle geprüft werden muss. Bis dahin zeigt die Seite die Summen, und es gibt keine Auswertung „Ereignisse im REM-Schlaf“.
- **Zeit:**
  - Die Uhr des Geräts kann um Minuten abweichen. Die Seite sagt das; die Zeiten werden nicht angeglichen.
  - Die Karte enthält lokale Zeiten in der Zeitzone, die die Person beim Upload genannt hat.
- **Ältere Uploads:** Sie haben noch keinen Datensatz `night`. Die Karte einmal erneut hochzuladen genügt. Schon bekannte Dateien werden nicht doppelt gespeichert, die Nächte aber neu gelesen.

## Regulatorik

- **Zweckbestimmung:** Anzeige und Zusammenfassung eigener Werte. Das passt.
- **MDR:** grün für Darstellung und Zählen. Die Zusammenhänge der Analysen werden wie bisher als zeitliche Zusammenhänge ohne Diagnose gezeigt, mit dem Hinweis für Therapiewerte.
- **Freigaben:** Die neuen Werte gehören zu den Bereichen Schlaf und CPAP-Therapie (`breathing`). Teilen folgt diesen Bereichen.
