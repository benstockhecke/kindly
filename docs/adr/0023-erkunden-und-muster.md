# ADR-0023: Frei erkunden, Detailgrad und Muster eines Werts

- Status: Angenommen (2026-12-02/03, Ben: „ein (Beispiel-)Tab, in dem der Nutzer vollkommen frei den Graphen on-the-fly ändern kann … mit Reglern spielen … via Checkbox Werte hinzufügt“; danach: „Bereiche collapsible … Diagramm größer … Detailgrad anpassbar … Muster im Zeitverlauf finden“)
- Datum: 2026-12-03
- Baut auf: [ADR-0021](0021-analyse-arbeitsflaeche.md)
- Geändert durch: [ADR-0105](0105-statistik-kalibriert.md)

## Entscheidung

1. **Fester Tab „Erkunden“** neben „Entdeckt“, als Spielwiese:
   - links alle Werte mit Häkchen (bis zu vier), nach Bereich aufklappbar, mit Suche;
   - oben Umschalter und Regler: Ansicht (Verlauf, X gegen Y, Muster), Zeitraum (14 Tage bis alles), Glättung (gleitendes Mittel über 1 bis 28 Tage), Versatz von Y (0 bis 3 Tage), Vorjahresvergleich, Darstellung, Skala, Auflösung, Tagesfilter;
   - jede Änderung zeichnet sofort neu.

   Gespeichert wird nichts. Die Einstellung bleibt nur im Browser. „Als Tab speichern“ macht daraus einen normalen Tab.
2. **Rechnen bleibt in Python.** Jede Änderung fragt den Server (`explore/data`, mit 120 ms Wartezeit, damit Regler nicht jede Zwischenstellung schicken). Er prüft und rechnet mit derselben Logik wie die Tabs, speichert aber nichts. Die Zeichenfunktionen teilen sich Tabs und Erkunden (`boardcharts.js`).
3. **Detailgrad:**
   - Auflösung Tage, Wochen (ab Montag) oder Monate, jeweils das Mittel;
   - Zoom durch Aufziehen eines Bereichs im Verlauf, mit „Ganzen Zeitraum zeigen“ zurück;
   - größere Diagramme auf „Erkunden“.
4. **Muster eines Werts** (neue Diagrammart, auch auf Tabs) mit Verfahren aus der Zeitreihenanalyse:
   - **Verlauf und Trend:** zentriertes 28-Tage-Mittel; dazu die lineare Steigung je 30 Tage mit 95-%-Bereich (Newey-West wie in der Analyse) und in Worten (steigend, fallend, kein klarer Trend).
   - **Brüche (Niveauwechsel):** binäre Segmentierung des Mittelwerts mit Strafterm 3 · ln(n) · σ²; σ wird robust aus den Tagesdifferenzen geschätzt, mindestens 14 Tage je Abschnitt, höchstens 5 Brüche. Ausdrücklich ein Hinweis, kein Beweis.
   - **Wochentage:** Mittel und mittlere Hälfte je Wochentag, dazu der Kruskal-Wallis-Test, ob die Tage sich mehr als zufällig unterscheiden (deutlich p < 0,01, erkennbar p < 0,05).
   - **Jahreszeit:** Mittel je Kalendermonat, sobald fast ein Jahr Daten da ist.
   - **Wiederkehrende Rhythmen:** Autokorrelation für 1 bis 35 Tage Abstand mit dem Zufallsband ± 1,96/√n; Spitzen werden genannt (etwa 7 Tage = Wochenrhythmus).

## Was wir dafür aufgeben

- Jede Reglerbewegung kostet eine Anfrage an den Server; bei sehr langen Reihen kann das Zeichnen kurz verzögern.
- Die Brucherkennung berücksichtigt keine Autokorrelation genau. Sie meldet eher zu viel als zu wenig; daher der Strafterm, die Mindestlänge und der Hinweis.
- Die Autokorrelation enthält auch den Trend. Ein langsamer Anstieg hebt alle Balken etwas an. Für saubere Rhythmen hilft ein kürzerer Zeitraum oder die Glättung aus.

## Nachtrag 2026-12-03: Zeitfenster und auffällige Muster auf „Entdeckt“

- **Ein Zeitfenster statt Zeitraum plus Zoom.** Ben: „kann ich schlecht herauszoomen … der Zeitraumregler ändert sich nicht passend zum Zoom“. Jetzt gibt es einen Zustand (Anfang, Ende), den alle Bedienwege ändern und anzeigen:
  - Regler mit zwei Griffen, Schnellwahl (14 T bis Alles), Hinein- und Herauszoomen (Faktor 2), Verschieben um ein halbes Fenster;
  - im Diagramm: Aufziehen, Doppelklick (heraus), Strg/⌘ + Mausrad.

  Das Mausrad ohne Taste scrollt weiter die Seite.
- **Auffällige Muster auf „Entdeckt“.** Die tägliche Entdeckung (Version 4) sucht je Wert das stärkste Muster mit strengen Schwellen:
  - Wochentage: p < 0,001 und Spanne ≥ 0,5 Standardabweichungen;
  - Niveauwechsel: ≥ 1 Standardabweichung;
  - Trend: ohne Wechsel, Gesamtänderung ≥ 0,8 Standardabweichungen, 95-%-Bereich ohne 0;
  - Rhythmus: Autokorrelation ≥ 0,2 und über dem doppelten Zufallsband, gerechnet nach Abzug des 28-Tage-Mittels.

  Gezeigt werden höchstens 6 Karten, höchstens 2 je Bereich, jede mit einem Satz und einem kleinen Bild. „Dieses Muster erkunden“ öffnet „Erkunden“ mit diesem Wert in der Ansicht „Muster“. Werte, die selbst Mittel über mehrere Tage sind (z. B. Unregelmäßigkeit über 7 Tage), sind ausgenommen: Ihre Trägheit sieht aus wie Stufen.
